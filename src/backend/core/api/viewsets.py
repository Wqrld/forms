"""API endpoints"""

import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.functional import cached_property
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

import rest_framework as drf
from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from core import models

from . import filters, permissions, serializers
from .utils import check_draft_revision

logger = logging.getLogger(__name__)

# pylint: disable=too-many-ancestors


class UserViewSet(drf.mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """User ViewSet"""

    permission_classes = [permissions.IsSelf]
    queryset = models.User.objects.all().filter(is_active=True)
    serializer_class = serializers.UserSerializer
    pagination_class = None

    @drf.decorators.action(
        detail=False,
        methods=["get"],
        url_name="me",
        url_path="me",
    )
    def get_me(self, request):
        """
        Return information on currently logged user
        """
        context = {"request": request}
        return drf.response.Response(self.get_serializer(request.user, context=context).data)


class Pagination(drf.pagination.PageNumberPagination):
    """Pagination letting the client choose the page size, up to a maximum."""

    max_page_size = settings.MAX_PAGE_SIZE
    page_size_query_param = "page_size"


class FormViewSet(
    drf.mixins.CreateModelMixin,
    drf.mixins.RetrieveModelMixin,
    drf.mixins.UpdateModelMixin,
    drf.mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    Forms of the authoring side.

    - List: `GET /forms/?scope=mine|shared|recent|favorites&title=&ordering=`
    - Update: `PUT|PATCH /forms/{id}/` requires an `If-Match` header holding the draft
      revision of the form (412 `draft_conflict` if it is outdated).
    - Trash: `DELETE /forms/{id}/` moves the form to the trash, `GET /forms/trashbin/` lists the
      forms the user owns in the trash, `POST /forms/{id}/restore/` and
      `DELETE /forms/{id}/hard-delete/` restore or definitively delete them.
    """

    pagination_class = Pagination
    permission_classes = [permissions.FormPermission]
    queryset = models.Form.objects.filter(hard_deleted_at__isnull=True)
    serializer_class = serializers.FormSerializer
    list_serializer_class = serializers.FormListSerializer
    trashbin_serializer_class = serializers.FormListSerializer

    def get_queryset(self):
        """Annotate the forms with the roles and favorite status of the current user."""
        user = self.request.user
        return (
            super()
            .get_queryset()
            .select_related("current_version")
            .annotate_user_roles(user)
            .annotate_is_favorite(user)
        )

    def get_serializer_class(self):
        """Use the serializer of the action, if any."""
        serializer_class = getattr(self, f"{self.action}_serializer_class", None)
        return serializer_class or super().get_serializer_class()

    def list(self, request, *args, **kwargs):
        """List the forms the user has access to."""
        queryset = self.get_queryset().filter(deleted_at__isnull=True, user_roles__len__gt=0)
        return self._paginated_response(queryset.order_by("-updated_at"))

    @drf.decorators.action(detail=False, methods=["get"])
    def trashbin(self, request, *args, **kwargs):
        """List the forms of the trash that the user owns, within the trashbin cutoff."""
        queryset = self.get_queryset().filter(
            deleted_at__gte=models.get_trashbin_cutoff(),
            user_roles__contains=[models.RoleChoices.OWNER],
        )
        return self._paginated_response(queryset.order_by("-deleted_at"))

    def _paginated_response(self, queryset):
        """Filter, paginate and serialize a queryset of forms."""
        filterset = filters.FormFilter(self.request.GET, queryset=queryset, request=self.request)
        if not filterset.is_valid():
            raise drf.exceptions.ValidationError(filterset.errors)
        page = self.paginate_queryset(filterset.qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def perform_create(self, serializer):
        """Return the form as seen by its creator, who is its owner."""
        serializer.save()
        serializer.instance = self.get_queryset().get(pk=serializer.instance.pk)

    @transaction.atomic
    def perform_update(self, serializer):
        """Update the form if the client holds its latest draft revision."""
        form = serializer.instance
        # Lock the form to serialise the draft writes, then compare with its fresh revision.
        models.Form.objects.select_for_update().get(pk=form.pk)
        form.refresh_from_db(fields=["draft_revision"])
        check_draft_revision(self.request, form, required=True)
        serializer.save()

    def perform_destroy(self, instance):
        """Move the form to the trash."""
        instance.soft_delete()

    @drf.decorators.action(detail=True, methods=["post"])
    def restore(self, request, *args, **kwargs):
        """Take the form out of the trash."""
        form = self.get_object()
        form.restore()
        return drf.response.Response(self.get_serializer(form).data)

    @drf.decorators.action(detail=True, methods=["delete"], url_path="hard-delete")
    def hard_delete(self, request, *args, **kwargs):
        """Permanently delete a form of the trash."""
        self.get_object().hard_delete()
        return drf.response.Response(status=drf.status.HTTP_204_NO_CONTENT)

    @drf.decorators.action(detail=True, methods=["post"])
    def duplicate(self, request, *args, **kwargs):
        """Copy the draft of the form for the current user, who becomes the owner of the copy."""
        copy = self.get_object().duplicate(request.user)
        copy = self.get_queryset().get(pk=copy.pk)
        return drf.response.Response(
            self.get_serializer(copy).data, status=drf.status.HTTP_201_CREATED
        )

    @drf.decorators.action(detail=True, methods=["post"])
    def publish(self, request, *args, **kwargs):
        """Freeze the draft in a new version, which responses are collected against."""
        form = self.get_object()
        # An anonymous editor, through a public edit link, leaves no author.
        form.publish(request.user if request.user.is_authenticated else None)
        return drf.response.Response(self.get_serializer(form).data)

    @drf.decorators.action(detail=True, methods=["post"], url_path="discard-changes")
    def discard_changes(self, request, *args, **kwargs):
        """Reset the draft to the current published version."""
        form = self.get_object()
        form.discard_changes()
        return drf.response.Response(self.get_serializer(form).data)

    @drf.decorators.action(detail=True, methods=["post"], url_path="toggle-accepting")
    def toggle_accepting(self, request, *args, **kwargs):
        """Open or close the form to new responses, without touching its draft."""
        form = self.get_object()
        serializer = serializers.AcceptingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        form.accepting_responses = serializer.validated_data["accepting_responses"]
        form.save(update_fields=["accepting_responses", "updated_at"])
        return drf.response.Response(self.get_serializer(form).data)

    @drf.decorators.action(detail=True, methods=["post", "delete"])
    def favorite(self, request, *args, **kwargs):
        """Mark (POST) or unmark (DELETE) the form as a favorite of the current user."""
        form = self.get_object()
        created = False
        if request.method == "POST":
            _favorite, created = models.FormFavorite.objects.get_or_create(
                form=form, user=request.user
            )
        else:
            models.FormFavorite.objects.filter(form=form, user=request.user).delete()
        form.is_favorite = request.method == "POST"
        return drf.response.Response(
            self.get_serializer(form).data,
            status=drf.status.HTTP_201_CREATED if created else drf.status.HTTP_200_OK,
        )


class QuestionViewSet(viewsets.ModelViewSet):
    """
    Questions of the draft of a form, nested under `/forms/{form_id}/`.

    Writes bump the draft revision of the form, which is returned as `draft_revision`. An
    `If-Match` header holding the revision is optional here (412 `draft_conflict` if outdated).
    """

    pagination_class = None
    permission_classes = [permissions.QuestionPermission]
    serializer_class = serializers.QuestionSerializer
    create_serializer_class = serializers.QuestionCreateSerializer

    @cached_property
    def form(self):
        """The parent form, annotated with the roles of the current user."""
        queryset = models.Form.objects.filter(hard_deleted_at__isnull=True)
        return get_object_or_404(
            queryset.annotate_user_roles(self.request.user), pk=self.kwargs["form_id"]
        )

    def get_queryset(self):
        """Questions of the parent form."""
        if getattr(self, "swagger_fake_view", False):  # schema generation has no form
            return models.Question.objects.none()
        return self.form.questions.all()

    def get_serializer_class(self):
        """Use the serializer of the action, if any."""
        serializer_class = getattr(self, f"{self.action}_serializer_class", None)
        return serializer_class or super().get_serializer_class()

    def _lock_form(self):
        """Lock the form to serialise the draft writes, and check the optional `If-Match`."""
        models.Form.objects.select_for_update().get(pk=self.form.pk)
        self.form.refresh_from_db(fields=["draft_revision"])
        check_draft_revision(self.request, self.form, required=False)

    def _revision_response(self, data=None, **kwargs):
        """Response of a write: its data and the new draft revision."""
        return drf.response.Response(
            {**(data or {}), "draft_revision": self.form.draft_revision}, **kwargs
        )

    def _check_capacity(self):
        """Raise if the form cannot get another question."""
        if self.form.questions.count() >= settings.FORMS_MAX_QUESTIONS:
            raise drf.exceptions.ValidationError(
                _("A form cannot have more than %(max)s questions.")
                % {"max": settings.FORMS_MAX_QUESTIONS},
                code="form_max_questions",
            )

    def _move(self, question, position):
        """Move a question to a position (an index, clamped to the number of questions)."""
        ids = list(self.form.questions.values_list("pk", flat=True))
        ids.remove(question.pk)
        ids.insert(position, question.pk)
        self.form.set_question_order(ids)
        question.position = ids.index(question.pk)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Insert a question at `position` (default: last), shifting the following ones."""
        self._lock_form()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self._check_capacity()
        position = serializer.validated_data.pop("position", None)
        question = serializer.save(form=self.form, position=self.form.questions.count())
        if position is not None:
            self._move(question, position)
        return self._revision_response(serializer.data, status=drf.status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        """Update a question, converting its config if its type changes."""
        self._lock_form()
        response = super().update(request, *args, **kwargs)
        return self._revision_response(response.data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Delete a question."""
        self._lock_form()
        self.get_object().delete()
        self.form.set_question_order(list(self.form.questions.values_list("pk", flat=True)))
        return self._revision_response()

    @drf.decorators.action(detail=True, methods=["post"])
    @transaction.atomic
    def duplicate(self, request, *args, **kwargs):
        """Copy a question right after the original."""
        self._lock_form()
        original = self.get_object()
        self._check_capacity()
        copy = models.Question.objects.create(
            form=self.form,
            position=self.form.questions.count(),
            type=original.type,
            title=original.title,
            description=original.description,
            required=original.required,
            config=original.config,
            validation=original.validation,
        )
        self._move(copy, original.position + 1)
        return self._revision_response(
            self.get_serializer(copy).data, status=drf.status.HTTP_201_CREATED
        )

    @drf.decorators.action(detail=False, methods=["post"])
    @transaction.atomic
    def reorder(self, request, *args, **kwargs):
        """Set the order of all the questions of the form in one go."""
        self._lock_form()
        serializer = serializers.QuestionReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.validated_data["order"]
        if sorted(order) != sorted(self.form.questions.values_list("pk", flat=True)):
            raise drf.exceptions.ValidationError(
                {"order": _("The order must list every question of the form exactly once.")},
                code="question_order_mismatch",
            )
        self.form.set_question_order(order)
        self.form.mark_draft_changed()
        return self._revision_response()


class ConfigView(drf.views.APIView):
    """API ViewSet for sharing some public settings."""

    permission_classes = [AllowAny]

    def get(self, request):
        """
        GET /api/v1.0/config/
            Return a dictionary of public settings.
        """
        array_settings = [
            "DRIVE_INTEGRATION_ENABLED",
            "ENVIRONMENT",
            "FORMS_ALLOW_PUBLIC_RESPONSES",
            "FORMS_MAX_QUESTIONS",
            "FRONTEND_THEME",
            "FRONTEND_MORE_LINK",
            "FRONTEND_HIDE_GAUFRE",
            "FRONTEND_SILENT_LOGIN_ENABLED",
            "FRONTEND_EXTERNAL_HOME_URL",
            "FRONTEND_RELEASE_NOTE_ENABLED",
            "FRONTEND_CSS_URL",
            "FRONTEND_JS_URL",
            "POSTHOG_KEY",
            "POSTHOG_HOST",
            "LANGUAGES",
            "LANGUAGE_CODE",
            "SENTRY_DSN",
        ]
        dict_settings = {}
        for setting in array_settings:
            if hasattr(settings, setting):
                dict_settings[setting] = getattr(settings, setting)

        dict_settings["theme_customization"] = self._load_theme_customization()

        return drf.response.Response(dict_settings)

    def _load_theme_customization(self):
        if not settings.THEME_CUSTOMIZATION_FILE_PATH:
            return {}

        cache_key = f"theme_customization_{slugify(settings.THEME_CUSTOMIZATION_FILE_PATH)}"
        theme_customization = cache.get(cache_key, {})
        if theme_customization:
            return theme_customization

        try:
            with open(settings.THEME_CUSTOMIZATION_FILE_PATH, "r", encoding="utf-8") as f:
                theme_customization = json.load(f)
        except FileNotFoundError:
            logger.error(
                "Configuration file not found: %s",
                settings.THEME_CUSTOMIZATION_FILE_PATH,
            )
        except json.JSONDecodeError:
            logger.error(
                "Configuration file is not a valid JSON: %s",
                settings.THEME_CUSTOMIZATION_FILE_PATH,
            )
        else:
            cache.set(
                cache_key,
                theme_customization,
                settings.THEME_CUSTOMIZATION_CACHE_TIMEOUT,
            )

        return theme_customization
