"""Failures of the Drive sync."""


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
