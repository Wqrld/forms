"""Permission handlers for the forms core app."""

from django.conf import settings
from django.http import Http404

from lasuite.drf.models.choices import RoleChoices
from rest_framework import permissions

from core.models import get_trashbin_cutoff

# Actions that are authorised by the ability of another action.
ACTION_TO_ABILITY = {
    "discard_changes": "update",
    "regenerate_slug": "accesses_manage",
}


class IsAuthenticated(permissions.BasePermission):
    """
    Allows access only to authenticated users. Alternative method checking the presence
    of the auth token to avoid hitting the database.
    """

    def has_permission(self, request, view):
        return bool(request.auth) or request.user.is_authenticated


class IsSelf(IsAuthenticated):
    """
    Allows access only to authenticated users. Alternative method checking the presence
    of the auth token to avoid hitting the database.
    """

    def has_object_permission(self, request, view, obj):
        """Write permissions are only allowed to the user itself."""
        return obj == request.user


def check_form_visible(form, user):
    """
    Raise a 404 on a trashed form, unless its owner is asking and the trashbin cutoff
    is not past: nobody else knows it exists.
    """
    if form.deleted_at and (
        form.deleted_at < get_trashbin_cutoff() or form.get_role(user) != RoleChoices.OWNER
    ):
        raise Http404


class FormPermission(IsAuthenticated):
    """Permission class of the FormViewSet: the ability of the action on the form."""

    def has_permission(self, request, view):
        if view.action in ("create", "list", "trashbin"):
            return super().has_permission(request, view)
        return True

    def has_object_permission(self, request, view, obj):
        """Check the ability matching the action on the form."""
        check_form_visible(obj, request.user)
        ability = ACTION_TO_ABILITY.get(view.action, view.action)
        return obj.get_abilities(request.user).get(ability, False)


class QuestionPermission(permissions.BasePermission):
    """Permission class of the QuestionViewSet: reading or editing the parent form."""

    def has_permission(self, request, view):
        """Questions are readable by who can retrieve the form, editable by who can update it."""
        check_form_visible(view.form, request.user)
        ability = "retrieve" if request.method in permissions.SAFE_METHODS else "update"
        return view.form.get_abilities(request.user).get(ability, False)


class ResponsePermission(permissions.BasePermission):
    """Permission class of the responses and exports of a form: explicit access only."""

    ABILITIES = {
        "list": "responses_list",
        "retrieve": "responses_list",
        "summary": "responses_list",
        "texts": "responses_list",
        "delete_all": "responses_delete",
        "destroy": "responses_delete",
        "create": "responses_export",
        "download": "responses_export",
    }

    def has_permission(self, request, view):
        """Check the ability matching the action on the parent form."""
        check_form_visible(view.form, request.user)
        ability = self.ABILITIES.get(view.action)
        return view.form.get_abilities(request.user).get(ability, False)


class NotificationPermission(IsAuthenticated):
    """Permission class of the notification subscription of the user to a form."""

    def has_permission(self, request, view):
        """Subscribing needs the ability of the parent form."""
        if not super().has_permission(request, view):
            return False
        check_form_visible(view.form, request.user)
        return view.form.get_abilities(request.user)["notifications_subscribe"]


class FormAccessPermission(IsAuthenticated):
    """Permission class of the accesses and invitations nested under a form."""

    def has_permission(self, request, view):
        """Creating needs to manage the accesses of the parent form."""
        if not super().has_permission(request, view):
            return False
        check_form_visible(view.form, request.user)
        if view.action == "create":
            return view.form.get_abilities(request.user)["accesses_manage"]
        return True

    def has_object_permission(self, request, view, obj):
        """Check the ability of the action on the object, and that the role may be set."""
        abilities = obj.get_abilities(request.user)
        requested_role = request.data.get("role") if request.data else None
        if requested_role and "set_role_to" in abilities:
            if requested_role not in abilities["set_role_to"]:
                return False
        return abilities.get(view.action, False)


class DriveSpreadsheetPermission(IsAuthenticated):
    """Permission class of the responses spreadsheet of a form (404 when Drive is disabled)."""

    ABILITIES = {
        "retrieve": "responses_list",
        "file": "responses_export",
        "create": "drive_link_manage",
        "destroy": "drive_link_manage",
        "sync": "drive_link_manage",
    }

    def has_permission(self, request, view):
        """Check the ability matching the action on the parent form."""
        if not settings.DRIVE_INTEGRATION_ENABLED:
            raise Http404
        if not super().has_permission(request, view):
            return False
        check_form_visible(view.form, request.user)
        return view.form.get_abilities(request.user).get(self.ABILITIES.get(view.action), False)
