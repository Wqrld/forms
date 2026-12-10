"""Helpers shared by the forms API viewsets."""

import hashlib
import hmac

from django.conf import settings
from django.utils.translation import gettext_lazy as _

from lasuite.drf.models.choices import LinkReachChoices
from rest_framework import exceptions, status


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


class NotYetOpen(exceptions.APIException):
    """The form is scheduled to open later."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = _("This form is not open yet.")
    default_code = "form_not_open"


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
    "not_yet_open": NotYetOpen,
    "login_required": LoginRequired,
    "not_invited": NotInvited,
    "already_responded": AlreadyResponded,
}


RESPONDENT_COOKIE = "forms_rid"
RESPONDENT_COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def get_client_fingerprint(form, request):
    """
    Hash of the random respondent cookie, scoped to the form (so that two forms cannot be
    linked through it), or None without cookie. It is never derived from the IP address.
    """
    cookie = request.COOKIES.get(RESPONDENT_COOKIE, "")
    if not 0 < len(cookie) <= 128:
        return None
    return hmac.new(
        settings.SECRET_KEY.encode(), f"{form.pk}:{cookie}".encode(), hashlib.sha256
    ).hexdigest()


def has_responded(form, user, fingerprint):
    """Whether this respondent (account, else cookie) already answered the form."""
    if user.is_authenticated:
        return form.responses.filter(respondent=user).exists()
    return bool(fingerprint) and form.responses.filter(client_fingerprint=fingerprint).exists()


def get_respond_blocker(form, user, fingerprint=None):
    """
    Return why the user cannot respond to a published form right now, or None if they can:
    one of the keys of RESPOND_ERRORS. Who the user is wins over the state of the form:
    somebody who could not answer an open form is never told about its closed state.
    """
    form_settings = form.current_version.schema["settings"]
    if not user.is_authenticated and (
        form.effective_response_reach != LinkReachChoices.PUBLIC
        or form_settings["collect_email"] == "verified"
    ):
        return "login_required"
    if not form.reach_allows(user):
        return "not_invited"
    state = form.response_state
    if state == "not_yet_open":
        return "not_yet_open"
    if state != "open":
        return "closed"
    if form_settings["limit_one_response"] and has_responded(form, user, fingerprint):
        return "already_responded"
    return None
