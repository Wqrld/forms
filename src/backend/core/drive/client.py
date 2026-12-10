"""
Clients writing the responses spreadsheet to Drive, acting for the owner of a `DriveConnection`.

`DRIVE_AUTH_MODE=fake` (development and tests) keeps the files in the media storage of Forms, so
that the whole sync path runs without Drive. The `direct` client (offline refresh token sent to
Drive's external API) needs the upstream `PUT items/{id}/content/` action, see doc 06 §4.
"""

import uuid

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone


class DriveError(Exception):
    """A sync failure that is retried; `code` is stored on the link and shown to the user."""

    code = "drive_unavailable"


class DriveAuthError(DriveError):
    """The connection of the owner no longer works: they must connect Drive again."""

    code = "drive_connection_revoked"


class DriveLockedError(DriveError):
    """The file is open (and locked) in an editor: retried later."""

    code = "drive_file_locked"


class DriveNotFoundError(DriveError):
    """The file was deleted, or the owner lost access to it: a new spreadsheet is needed."""

    code = "drive_file_not_found"


class DriveTooLargeError(DriveError):
    """The file is larger than Drive accepts: the exports must be used instead."""

    code = "drive_file_too_large"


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


def get_open_url(item_id):
    """Where the user opens a file in Drive."""
    return f"{(settings.DRIVE_APP_URL or '').rstrip('/')}/explorer/items/files/{item_id}"


def get_drive_client(connection):
    """The client of the configured `DRIVE_AUTH_MODE`."""
    if not connection.is_active:
        raise DriveAuthError()
    if settings.DRIVE_AUTH_MODE == "fake":
        return FakeDriveClient(connection)
    raise ImproperlyConfigured(
        f"DRIVE_AUTH_MODE={settings.DRIVE_AUTH_MODE} is not implemented yet, use `fake`."
    )
