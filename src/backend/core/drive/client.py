"""
Clients writing the responses spreadsheet to Drive, acting for the owner of a `DriveConnection`.

`DRIVE_AUTH_MODE=fake` (development and tests) keeps the files in the media storage of Forms, so
that the whole sync path runs without Drive. The `direct` client (user access tokens minted from
the offline refresh token, sent to Drive's external API) needs the upstream
`PUT items/{id}/content/` action, see doc 06 §4.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

import requests

from .errors import (
    DriveAuthError,
    DriveError,
    DriveLockedError,
    DriveNotFoundError,
    DriveTooLargeError,
)
from .tokens import get_access_token


class BaseDriveClient:
    """Operations the sync needs from Drive, for the user of `connection`."""

    def __init__(self, connection):
        self.connection = connection

    def get_or_create_folder(self):
        """Id of the `DRIVE_FOLDER_NAME` folder of the user's main workspace (created if needed)."""
        raise NotImplementedError

    def create_file(self, parent_id, filename, content, mimetype):
        """Create a file in the folder `parent_id` and return its id."""
        raise NotImplementedError

    def update_content(self, item_id, content, mimetype):
        """Replace the content of the file `item_id`."""
        raise NotImplementedError

    @staticmethod
    def check_size(content):
        """Refuse what Drive would refuse."""
        if len(content) > settings.DRIVE_MAX_FILE_SIZE:
            raise DriveTooLargeError()


class FakeDriveClient(BaseDriveClient):
    """Development stand-in of Drive: files live under `fake-drive/` in the media storage."""

    @staticmethod
    def get_key(item_id):
        """Storage key of a fake file."""
        return f"fake-drive/{item_id}"

    def _touch(self):
        self.connection.last_used_at = timezone.now()
        self.connection.save(update_fields=["last_used_at", "updated_at"])

    def get_or_create_folder(self):
        """One stable fake folder per user."""
        self._touch()
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"forms-fake-drive:{self.connection.user_id}"))

    def create_file(self, parent_id, filename, content, mimetype):
        """Store the content under a new id."""
        self.check_size(content)
        item_id = str(uuid.uuid4())
        default_storage.save(self.get_key(item_id), ContentFile(content))
        self._touch()
        return item_id

    def update_content(self, item_id, content, mimetype):
        """Overwrite the content; a missing file behaves as one deleted in Drive."""
        self.check_size(content)
        key = self.get_key(item_id)
        if not default_storage.exists(key):
            raise DriveNotFoundError()
        default_storage.delete(key)
        default_storage.save(key, ContentFile(content))
        self._touch()


class DirectDriveClient(BaseDriveClient):
    """Calls Drive's external API with access tokens of the user (doc 06 §3, option A)."""

    timeout = (10, 30)

    @property
    def base_url(self):
        """Root of Drive's external API."""
        return settings.DRIVE_API_URL.rstrip("/")

    def _send(self, method, url, token, **kwargs):
        try:
            return requests.request(
                method,
                url,
                headers={"Authorization": f"Bearer {token}", **kwargs.pop("headers", {})},
                timeout=self.timeout,
                **kwargs,
            )
        except requests.RequestException as error:
            raise DriveError() from error

    def _request(self, method, path, **kwargs):
        """
        Call Drive. A rejected token is replaced once; the status codes map to the sync errors.
        """
        url = f"{self.base_url}/{path}"
        token = get_access_token(self.connection)
        response = self._send(method, url, token, **kwargs)
        if response.status_code == 401:
            token = get_access_token(self.connection, stale_token=token)
            response = self._send(method, url, token, **kwargs)
        self._raise_for_status(response)
        self._touch()
        return response

    @staticmethod
    def _get_code(response):
        try:
            return str(response.json().get("code", ""))
        except (ValueError, AttributeError):
            return ""

    def _raise_for_status(self, response):
        status = response.status_code
        code = self._get_code(response)
        if status == 401:
            raise DriveAuthError()
        if status in (403, 404):
            raise DriveNotFoundError()
        if status == 409 and code == "item_locked":
            raise DriveLockedError()
        if status == 413 or code in ("file_size_exceeded", "item_too_large"):
            raise DriveTooLargeError()
        if status >= 400:
            raise DriveError()

    def _touch(self):
        self.connection.last_used_at = timezone.now()
        self.connection.save(update_fields=["last_used_at", "updated_at"])

    def _list(self, path, params):
        """All the items of a (paginated or not) list endpoint."""
        results, page = [], 1
        while page:
            data = self._request("GET", path, params={**params, "page": page}).json()
            if isinstance(data, list):
                return results + data
            results += data.get("results", [])
            page = page + 1 if data.get("next") else 0
        return results

    def get_or_create_folder(self):
        """The `DRIVE_FOLDER_NAME` folder of the main workspace, created when missing."""
        workspaces = self._list("items/", {"type": "folder"})
        workspace = next((item for item in workspaces if item.get("main_workspace")), None)
        if workspace is None:
            raise DriveNotFoundError()
        name = settings.DRIVE_FOLDER_NAME
        children = self._list(
            f"items/{workspace['id']}/children/", {"type": "folder", "title": name}
        )
        folder = next((item for item in children if item.get("title") == name), None)
        if folder is None:
            response = self._request(
                "POST", f"items/{workspace['id']}/children/", json={"type": "folder", "title": name}
            )
            folder = response.json()
        return str(folder["id"])

    def create_file(self, parent_id, filename, content, mimetype):
        """Create the item, upload the bytes to its presigned URL, then tell Drive."""
        self.check_size(content)
        response = self._request(
            "POST", f"items/{parent_id}/children/", json={"type": "file", "filename": filename}
        )
        item = response.json()
        try:
            upload = requests.put(
                item["policy"],
                data=content,
                headers={"x-amz-acl": "private", "Content-Type": mimetype},
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            raise DriveError() from error
        if upload.status_code >= 400:
            raise DriveError()
        self._request("POST", f"items/{item['id']}/upload-ended/")
        return str(item["id"])

    def update_content(self, item_id, content, mimetype):
        """Replace the content (upstream action proposed in doc 06 §4)."""
        self.check_size(content)
        self._request(
            "PUT", f"items/{item_id}/content/", data=content, headers={"Content-Type": mimetype}
        )


def get_open_url(item_id):
    """Where the user opens a file in Drive."""
    return f"{(settings.DRIVE_APP_URL or '').rstrip('/')}/explorer/items/files/{item_id}"


def get_drive_client(connection):
    """The client of the configured `DRIVE_AUTH_MODE`."""
    if not connection.is_active:
        raise DriveAuthError()
    if settings.DRIVE_AUTH_MODE == "fake":
        return FakeDriveClient(connection)
    if not settings.DRIVE_API_URL or not settings.OIDC_OP_TOKEN_ENDPOINT:
        raise ImproperlyConfigured(
            "DRIVE_AUTH_MODE=direct needs DRIVE_API_URL and OIDC_OP_TOKEN_ENDPOINT."
        )
    return DirectDriveClient(connection)
