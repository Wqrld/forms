"""Test that submitting a response triggers the notification of the collaborators."""

from unittest import mock

import pytest

from core import models
from core.tests.public.conftest import submit

pytestmark = pytest.mark.django_db


def test_api_public_forms_submit_notifies_on_commit(
    client, form, django_capture_on_commit_callbacks
):
    """The notification is queued once the response is committed, never before."""
    with mock.patch("core.api.viewsets.notify_new_response.delay") as delay:
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            response = submit(client, form)
        delay.assert_not_called()
        for callback in callbacks:
            callback()

    assert response.status_code == 201
    delay.assert_called_once_with(str(models.Response.objects.get().id))


def test_api_public_forms_submit_invalid_does_not_notify(
    client, form, django_capture_on_commit_callbacks
):
    """A rejected submission queues nothing."""
    with mock.patch("core.api.viewsets.notify_new_response.delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            response = submit(client, form, answers={})

    assert response.status_code == 400
    delay.assert_not_called()
