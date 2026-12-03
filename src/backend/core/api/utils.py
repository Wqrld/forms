"""Helpers shared by the forms API viewsets."""

from django.utils.translation import gettext_lazy as _

from lasuite.drf.models.choices import LinkReachChoices
from rest_framework import exceptions, status

from core import models


class DraftConflict(exceptions.APIException):
    """The draft was modified since the client loaded it."""

    status_code = status.HTTP_412_PRECONDITION_FAILED
    default_detail = _("This form was modified since you loaded it.")
    default_code = "draft_conflict"


class PreconditionRequired(exceptions.APIException):
    """The request must be conditional."""

    status_code = status.HTTP_428_PRECONDITION_REQUIRED
    default_detail = _("The If-Match header is required.")
    default_code = "precondition_required"


def check_draft_revision(request, form, required):
    """
    Compare the `If-Match` header of the request with the draft revision of the form.
    Raise DraftConflict on a mismatch, and PreconditionRequired if the header is
    missing while `required`.
    """
    if_match = request.headers.get("If-Match")
    if if_match is None:
        if required:
            raise PreconditionRequired()
        return
    if if_match.strip('"') != str(form.draft_revision):
        raise DraftConflict()


class FormClosed(exceptions.APIException):
    """The form does not accept responses (closed, scheduled out or switched off)."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = _("This form is closed.")
    default_code = "form_closed"


class LoginRequired(exceptions.APIException):
    """The respondent must sign in to answer."""

    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = _("You must sign in to answer this form.")
    default_code = "login_required"


class NotInvited(exceptions.APIException):
    """The respondent is signed in but is not allowed to answer."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = _("You are not invited to answer this form.")
    default_code = "not_invited"


class AlreadyResponded(exceptions.APIException):
    """The form accepts a single response per respondent."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = _("You have already answered this form.")
    default_code = "already_responded"


class VersionOutdated(exceptions.APIException):
    """The form was published again and the answers do not fit its new version."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = _("This form was updated, please reload it.")
    default_code = "version_outdated"


RESPOND_ERRORS = {
    "closed": FormClosed,
    "login_required": LoginRequired,
    "not_invited": NotInvited,
    "already_responded": AlreadyResponded,
}


def get_respond_blocker(form, user):
    """
    Return why the user cannot respond to a published form right now, or None if they can:
    one of the keys of RESPOND_ERRORS.
    """
    settings = form.current_version.schema["settings"]
    is_open = form.status == models.FormStatusChoices.PUBLISHED and form.accepting_responses
    if not user.is_authenticated and (
        form.response_reach != LinkReachChoices.PUBLIC or settings["collect_email"] == "verified"
    ):
        return "login_required"
    if not form.can_respond(user):
        return "closed" if not is_open else "not_invited"
    if (
        settings["limit_one_response"]
        and user.is_authenticated
        and form.responses.filter(respondent=user).exists()
    ):
        return "already_responded"
    return None
