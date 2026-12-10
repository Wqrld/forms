"""Admin classes and registrations for core app."""

from django.contrib import admin
from django.contrib.auth import admin as auth_admin
from django.utils.translation import gettext_lazy as _

from core import models


@admin.register(models.User)
class UserAdmin(auth_admin.UserAdmin):
    """Admin class for the User model"""

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "id",
                    "admin_email",
                    "password",
                )
            },
        ),
        (
            _("Personal info"),
            {
                "fields": (
                    "sub",
                    "email",
                    "full_name",
                    "short_name",
                    "language",
                    "timezone",
                )
            },
        ),
        (
            _("Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_device",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (_("Important dates"), {"fields": ("created_at", "updated_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2"),
            },
        ),
    )
    list_display = (
        "id",
        "sub",
        "full_name",
        "admin_email",
        "email",
        "is_active",
        "is_staff",
        "is_superuser",
        "is_device",
        "created_at",
        "updated_at",
    )
    list_filter = ("is_staff", "is_superuser", "is_device", "is_active")
    ordering = (
        "is_active",
        "-is_superuser",
        "-is_staff",
        "-is_device",
        "-updated_at",
        "full_name",
    )
    readonly_fields = (
        "id",
        "sub",
        "email",
        "full_name",
        "short_name",
        "created_at",
        "updated_at",
    )
    search_fields = ("id", "sub", "admin_email", "email", "full_name")


class QuestionInline(admin.TabularInline):
    """Inline for the draft questions of a form."""

    model = models.Question
    extra = 0
    fields = ("position", "type", "title", "required")


class FormAccessInline(admin.TabularInline):
    """Inline for the accesses of a form."""

    model = models.FormAccess
    extra = 0
    raw_id_fields = ("user",)


@admin.register(models.Form)
class FormAdmin(admin.ModelAdmin):
    """Admin class for the Form model"""

    list_display = (
        "title",
        "slug",
        "status",
        "is_blocked",
        "creator",
        "response_count",
        "created_at",
    )
    list_filter = ("status", "response_reach", "is_blocked")
    actions = ("block_forms", "unblock_forms")
    search_fields = ("id", "title", "slug", "creator__email")
    raw_id_fields = ("creator", "current_version", "duplicated_from")
    readonly_fields = ("id", "slug", "draft_revision", "response_count", "created_at", "updated_at")
    inlines = (QuestionInline, FormAccessInline)

    @admin.action(description=_("Block the selected forms (abuse)"))
    def block_forms(self, request, queryset):
        """Respondents cannot see nor answer a blocked form anymore."""
        count = queryset.update(is_blocked=True)
        self.message_user(request, _("%(count)d form(s) blocked.") % {"count": count})

    @admin.action(description=_("Unblock the selected forms"))
    def unblock_forms(self, request, queryset):
        """Give the forms back to their respondents."""
        count = queryset.update(is_blocked=False)
        self.message_user(request, _("%(count)d form(s) unblocked.") % {"count": count})


@admin.register(models.FormVersion)
class FormVersionAdmin(admin.ModelAdmin):
    """Admin class for the FormVersion model: versions are immutable, so read-only."""

    list_display = ("form", "number", "schema_version", "published_by", "published_at")
    search_fields = ("form__title", "form__id")
    raw_id_fields = ("form", "published_by")
    readonly_fields = ("form", "number", "schema_version", "schema", "published_by", "published_at")


@admin.register(models.Response)
class ResponseAdmin(admin.ModelAdmin):
    """Admin class for the Response model"""

    list_display = ("form", "number", "respondent", "submitted_at")
    search_fields = ("form__title", "form__id", "id")
    raw_id_fields = ("form", "form_version", "respondent")


@admin.register(models.Invitation)
class InvitationAdmin(admin.ModelAdmin):
    """Admin class for the Invitation model"""

    list_display = ("email", "form", "role", "issuer", "created_at")
    search_fields = ("email", "form__title")
    raw_id_fields = ("form", "issuer")


@admin.register(models.NotificationSubscription)
class NotificationSubscriptionAdmin(admin.ModelAdmin):
    """Admin class for the NotificationSubscription model"""

    list_display = ("form", "user", "mode", "include_answers")
    list_filter = ("mode",)
    search_fields = ("form__title", "user__email")
    raw_id_fields = ("form", "user")


@admin.register(models.EmailDelivery)
class EmailDeliveryAdmin(admin.ModelAdmin):
    """Admin class for the EmailDelivery model: a read-only audit log."""

    list_display = ("kind", "recipient", "form", "status", "sent_at")
    list_filter = ("kind", "status")
    search_fields = ("recipient", "form__title")
    raw_id_fields = ("form", "response")
    readonly_fields = ("kind", "form", "response", "recipient", "status", "error", "sent_at")


@admin.register(models.DriveConnection)
class DriveConnectionAdmin(admin.ModelAdmin):
    """Admin class for the DriveConnection model: tokens are never shown."""

    list_display = ("user", "status", "last_used_at", "created_at")
    list_filter = ("status",)
    search_fields = ("user__email",)
    raw_id_fields = ("user",)
    exclude = ("refresh_token", "access_token")


@admin.register(models.DriveSpreadsheetLink)
class DriveSpreadsheetLinkAdmin(admin.ModelAdmin):
    """Admin class for the DriveSpreadsheetLink model."""

    list_display = ("form", "owner", "status", "last_error", "last_synced_at")
    list_filter = ("status", "file_format")
    search_fields = ("form__title", "owner__email")
    raw_id_fields = ("form", "owner")


@admin.register(models.Export)
class ExportAdmin(admin.ModelAdmin):
    """Admin class for the Export model."""

    list_display = ("form", "requested_by", "format", "status", "expires_at")
    list_filter = ("status", "format")
    raw_id_fields = ("form", "requested_by")
