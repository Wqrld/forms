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

# - Routes nested under a form
form_related_router = SimpleRouter()
form_related_router.register("questions", viewsets.QuestionViewSet, basename="form_questions")

urlpatterns = [
    path(
        f"api/{settings.API_VERSION}/",
        include(
            [
                *router.urls,
                *oidc_urls,
                path("forms/<uuid:form_id>/", include(form_related_router.urls)),
            ]
        ),
    ),
    path(f"api/{settings.API_VERSION}/config/", viewsets.ConfigView.as_view()),
]
