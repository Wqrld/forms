"""Helpers shared by the forms API viewsets."""

from django.utils.translation import gettext_lazy as _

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
