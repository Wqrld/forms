# ruff: noqa: S106
"""create_demo management command"""

import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core import factories

from demo import defaults


class Timeit:
    """A utility context manager to time execution."""

    def __init__(self, stdout, sentence):
        """Set the sentence to be displayed for timing information."""
        self.sentence = sentence
        self.start = None
        self.stdout = stdout

    def __enter__(self):
        """Start timer upon entering context manager."""
        self.start = time.perf_counter()
        self.stdout.write(self.sentence, ending=".")

    def __exit__(self, exc_type, exc_value, exc_tb):
        """Display elapsed time upon leaving context manager."""
        if exc_type is None:
            self.stdout.write(f" Took {time.perf_counter() - self.start:g} seconds")


def create_user(email, language=None):
    """Create a regular user identified by its email"""
    return factories.UserFactory(
        admin_email=email,
        email=email,
        sub=email,
        password="!",
        is_superuser=False,
        is_active=True,
        is_staff=False,
        **({"language": language} if language else {}),
    )


def create_demo(stdout):
    """
    Create a database with demo data for developers to work in a realistic environment.
    """
    with Timeit(stdout, "Creating users"):
        for user_id in range(defaults.NB_OBJECTS["users"]):
            create_user(f"user.test{user_id:d}@example.org")

    with Timeit(stdout, "Creating development users"):
        for dev_user in defaults.DEV_USERS:
            create_user(dev_user["email"], dev_user["language"])


class Command(BaseCommand):
    """A management command to create a demo database."""

    help = __doc__

    def add_arguments(self, parser):
        """Add argument to require forcing execution when not in debug mode."""
        parser.add_argument(
            "-f",
            "--force",
            action="store_true",
            default=False,
            help="Force command execution despite DEBUG is set to False",
        )

    def handle(self, *args, **options):
        """Handling of the management command."""
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                (
                    "This command is not meant to be used in production environment "
                    "except you know what you are doing, if so use --force parameter"
                )
            )

        create_demo(self.stdout)
