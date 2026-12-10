"""URL configuration for the core app."""

from django.conf import settings
from django.urls import include, path

from lasuite.oidc_login.urls import urlpatterns as oidc_urls
from rest_framework.routers import DefaultRouter, SimpleRouter

from core.api import viewsets

# - Main endpoints
router = DefaultRouter()
router.register("forms", viewsets.FormViewSet, basename="forms")
router.register("users", viewsets.UserViewSet, basename="users")
router.register("public/forms", viewsets.PublicFormViewSet, basename="public_forms")

# - Routes nested under a form
form_related_router = SimpleRouter()
form_related_router.register("questions", viewsets.QuestionViewSet, basename="form_questions")
form_related_router.register("responses", viewsets.ResponseViewSet, basename="form_responses")
form_related_router.register("accesses", viewsets.FormAccessViewSet, basename="form_accesses")
form_related_router.register("invitations", viewsets.InvitationViewSet, basename="form_invitations")
form_related_router.register(
    "notifications", viewsets.NotificationViewSet, basename="form_notifications"
)
form_related_router.register("exports", viewsets.ExportViewSet, basename="form_exports")

urlpatterns = [
    path(
        f"api/{settings.API_VERSION}/",
        include(
            [
                *router.urls,
                *oidc_urls,
                path("forms/<uuid:form_id>/", include(form_related_router.urls)),
                path(
                    "forms/<uuid:form_id>/drive-spreadsheet/",
                    viewsets.DriveSpreadsheetViewSet.as_view(
                        {"get": "retrieve", "post": "create", "delete": "destroy"}
                    ),
                    name="form_drive_spreadsheet",
                ),
                path(
                    "forms/<uuid:form_id>/drive-spreadsheet/sync/",
                    viewsets.DriveSpreadsheetViewSet.as_view({"post": "sync"}),
                    name="form_drive_spreadsheet_sync",
                ),
                path(
                    "forms/<uuid:form_id>/drive-spreadsheet/file/",
                    viewsets.DriveSpreadsheetViewSet.as_view({"get": "file"}),
                    name="form_drive_spreadsheet_file",
                ),
                path("drive/connection/", viewsets.DriveConnectionView.as_view()),
                path("drive/connect/", viewsets.DriveConnectView.as_view()),
                path("drive/callback/", viewsets.DriveCallbackView.as_view()),
                path(
                    "notifications/unsubscribe/",
                    viewsets.UnsubscribeView.as_view(),
                    name="notifications_unsubscribe",
                ),
            ]
        ),
    ),
    path(f"api/{settings.API_VERSION}/config/", viewsets.ConfigView.as_view()),
]
