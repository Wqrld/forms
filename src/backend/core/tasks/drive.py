"""
Drive tasks: they are defined with the sync, in `core.drive.sync`; importing it here registers
them when Celery autodiscovers `core.tasks`.
"""

import core.drive.sync  # noqa: F401 # pylint: disable=unused-import
