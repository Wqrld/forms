"""Test the `create_demo` management command"""

from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

import pytest

from core import models

pytestmark = pytest.mark.django_db


@mock.patch("demo.defaults.NB_OBJECTS", {"users": 10})
@override_settings(DEBUG=True)
def test_commands_create_demo():
    """The create_demo management command should create objects as expected."""
    call_command("create_demo")

    assert models.User.objects.count() == 11

    dev_user = models.User.objects.get(email="forms@example.org")
    assert dev_user.sub == "forms@example.org"
    assert dev_user.language == "en-us"


@override_settings(DEBUG=False)
def test_commands_create_demo_not_in_debug():
    """The create_demo management command should refuse to run when DEBUG is False."""
    with pytest.raises(CommandError):
        call_command("create_demo")

    assert models.User.objects.exists() is False
