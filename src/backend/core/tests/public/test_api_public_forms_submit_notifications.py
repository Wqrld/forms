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


@pytest.mark.parametrize(
    ("copy_setting", "send_copy", "expected"),
    [
        ("off", True, False),
        ("opt_in", False, False),
        ("opt_in", True, True),
        ("always", False, True),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_api_public_forms_submit_queues_the_receipt(  # noqa: PLR0913
    client, form, django_capture_on_commit_callbacks, copy_setting, send_copy, expected
):
    """The copy is queued when the form always sends it, or asks and the respondent ticked."""
    form.settings.send_respondent_copy = copy_setting
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)

    with (
        mock.patch("core.api.viewsets.notify_new_response.delay"),
        mock.patch("core.api.viewsets.send_respondent_receipt.delay") as delay,
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = submit(client, form, send_copy=send_copy)

    assert response.status_code == 201
    if expected:
        delay.assert_called_once_with(str(models.Response.objects.get().id))
    else:
        delay.assert_not_called()
