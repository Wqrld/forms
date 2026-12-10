"""Model fields of the forms core application."""

import base64
import hashlib

from django.conf import settings
from django.db import models

from cryptography.fernet import Fernet, InvalidToken


def get_fernet():
    """The cipher of the stored secrets: `DRIVE_TOKEN_ENCRYPTION_KEY`, else one from SECRET_KEY."""
    key = settings.DRIVE_TOKEN_ENCRYPTION_KEY
    if not key:
        digest = hashlib.sha256(f"forms-drive-tokens:{settings.SECRET_KEY}".encode()).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


class EncryptedTextField(models.TextField):
    """A text encrypted at rest with Fernet; a value that cannot be decrypted reads as ''."""

    def get_prep_value(self, value):
        """Encrypt before saving."""
        value = super().get_prep_value(value)  # pylint: disable=no-member
        if not value:
            return value
        return get_fernet().encrypt(value.encode()).decode()

    def from_db_value(self, value, _expression, _connection):
        """Decrypt when loading (an outdated key gives '', the token must be obtained again)."""
        if not value:
            return value
        try:
            return get_fernet().decrypt(value.encode()).decode()
        except InvalidToken:
            return ""
