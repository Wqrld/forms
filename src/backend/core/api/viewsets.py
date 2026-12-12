"""API endpoints"""
# pylint: disable=too-many-lines

import json
import logging
import secrets
from collections.abc import Mapping
from datetime import timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.conf import settings
from django.contrib.postgres.search import TrigramSimilarity
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import F, Max
from django.db.models.expressions import RawSQL
from django.http import FileResponse, Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.utils.functional import cached_property
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

import rest_framework as drf
from django_filters.rest_framework import DjangoFilterBackend
from lasuite.drf.models.choices import PRIVILEGED_ROLES
from lasuite.drf.throttling import MonitoredScopedRateThrottle
from rest_framework import viewsets
from rest_framework.exceptions import ErrorDetail
from rest_framework.permissions import AllowAny
from rest_framework.throttling import UserRateThrottle

from core import exports, models, notifications, responses
from core.drive import oidc as drive_oidc
from core.drive import sync as drive_sync
from core.drive.client import FakeDriveClient
from core.drive.workbook import MIMETYPES
from core.questions import AnswersValidationError, clean_answers
from core.tasks import (
    notify_new_response,
    send_invitation_email,
    send_respondent_receipt,
)
from core.tasks.exports import prepare_export

from . import filters, permissions, serializers
from .utils import (
    RESPOND_ERRORS,
    RESPONDENT_COOKIE,
    RESPONDENT_COOKIE_MAX_AGE,
    VersionOutdated,
    check_draft_revision,
    get_client_fingerprint,
    get_respond_blocker,
    has_responded,
)

logger = logging.getLogger(__name__)

# pylint: disable=too-many-ancestors


class UserListThrottleBurst(UserRateThrottle):
    """Throttle of the users search, short term."""

    scope = "user_list_burst"


class UserListThrottleSustained(UserRateThrottle):
    """Throttle of the users search, long term."""

    scope = "user_list_sustained"


class UserViewSet(drf.mixins.UpdateModelMixin, drf.mixins.ListModelMixin, viewsets.GenericViewSet):
    """User ViewSet: search users by email, and the current user."""

    permission_classes = [permissions.IsSelf]
    queryset = models.User.objects.all().filter(is_active=True)
    serializer_class = serializers.UserSerializer
    pagination_class = None
    throttle_classes = []

    def get_throttles(self):
        """Only the search is throttled."""
        self.throttle_classes = []
        if self.action == "list":
            self.throttle_classes = [UserListThrottleBurst, UserListThrottleSustained]
        return super().get_throttles()

    def get_serializer_class(self):
        """The search exposes the least possible of the users."""
        if self.action == "list":
            return serializers.UserSearchSerializer
        return super().get_serializer_class()

    def get_queryset(self):
        """
        On list: the users matching the `q` query (at least 5 characters), by levenshtein
        distance when it looks like an email (typos tolerated), else by trigram similarity
        on the email. `form_id` excludes the users who already have an access to the form.
        """
        queryset = self.queryset
        if self.action != "list":
            return queryset

        if form_id := self.request.query_params.get("form_id", ""):
            queryset = queryset.exclude(formaccess__form_id=form_id)

        if not (query := self.request.query_params.get("q", "")) or len(query) < 5:
            return queryset.none()

        if "@" in query:
            return (
                queryset.annotate(distance=RawSQL("levenshtein(email::text, %s::text)", (query,)))
                .filter(distance__lte=3)
                .order_by("distance", "email")[: settings.API_USERS_LIST_LIMIT]
            )

        # Filter first by similarity with the index, then compute the scores to sort
        return (
            queryset.filter(email__trigram_word_similar=query)
            .annotate(similarity=TrigramSimilarity("email", query))
            .filter(similarity__gt=0.2)
            .order_by("-similarity", "email")[: settings.API_USERS_LIST_LIMIT]
        )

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
    throttle_scope = None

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
        # The schedule and the limit are live settings, outside of the draft revision.
        data = self.request.data
        live_only = (
            isinstance(data, Mapping) and bool(data) and set(data) <= serializers.LIVE_FORM_FIELDS
        )
        check_draft_revision(self.request, form, required=not live_only)
        serializer.save()

    def perform_destroy(self, instance):
        """Move the form to the trash."""
        instance.soft_delete()

    @drf.decorators.action(detail=True, methods=["post"])
    def restore(self, request, *args, **kwargs):
        """Take the form out of the trash."""
        form = self.get_object()
        form.restore()
        drive_sync.mark_dirty(form.pk)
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
        with transaction.atomic():
            form.publish(request.user if request.user.is_authenticated else None)
            drive_sync.mark_dirty(form.pk)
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

    @drf.decorators.action(
        detail=True,
        methods=["post"],
        url_path="regenerate-slug",
        throttle_classes=[MonitoredScopedRateThrottle],
        throttle_scope="regenerate_slug",
    )
    def regenerate_slug(self, request, *args, **kwargs):
        """Replace the slug of the form: the previous respond link stops working."""
        form = self.get_object()
        form.slug = models.generate_slug()
        form.save(update_fields=["slug", "updated_at"])
        return drf.response.Response(self.get_serializer(form).data)

    @drf.decorators.action(detail=True, methods=["put"], url_path="link-configuration")
    def link_configuration(self, request, *args, **kwargs):
        """Update who the edit link lets in, and with which role (not who can respond)."""
        form = self.get_object()
        serializer = serializers.FormLinkSerializer(form, data=request.data)
        serializer.is_valid(raise_exception=True)
        form.link_reach = serializer.validated_data["link_reach"]
        form.link_role = serializer.validated_data.get("link_role", form.link_role)
        form.save(update_fields=["link_reach", "link_role", "updated_at"])
        return drf.response.Response(serializer.data)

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


class FormChildMixin:
    """Mixin of the viewsets nested under `/forms/{form_id}/`."""

    @cached_property
    def form(self):
        """The parent form, annotated with the roles of the current user."""
        queryset = models.Form.objects.filter(hard_deleted_at__isnull=True)
        return get_object_or_404(
            queryset.annotate_user_roles(self.request.user), pk=self.kwargs["form_id"]
        )


class FormAccessViewSet(
    FormChildMixin,
    drf.mixins.CreateModelMixin,
    drf.mixins.DestroyModelMixin,
    drf.mixins.ListModelMixin,
    drf.mixins.RetrieveModelMixin,
    drf.mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Accesses of a form, nested under `/forms/{form_id}/`.

    Whoever can see the form lists its owners and administrators (without their email);
    owners and administrators list everybody and manage the accesses. Only owners grant
    the owner role, and the last owner can be neither removed nor demoted.
    """

    pagination_class = None
    permission_classes = [permissions.FormAccessPermission]
    serializer_class = serializers.FormAccessSerializer

    def get_serializer_class(self):
        """Light serializer, without emails, for the users who cannot manage accesses."""
        if self.form.get_role(self.request.user) in PRIVILEGED_ROLES:
            return serializers.FormAccessSerializer
        return serializers.FormAccessLightSerializer

    def get_serializer_context(self):
        """Add the id of the form to the context of the serializer."""
        context = super().get_serializer_context()
        context["form_id"] = self.kwargs["form_id"]
        return context

    def get_queryset(self):
        """Accesses of the form, annotated with the roles of the current user."""
        if getattr(self, "swagger_fake_view", False):  # schema generation has no form
            return models.FormAccess.objects.none()
        queryset = (
            models.FormAccess.objects.filter(form_id=self.kwargs["form_id"])
            .select_related("user")
            .annotate_user_roles(self.request.user)
        )
        if self.action == "list":
            role = self.form.get_role(self.request.user)
            if not role:
                return queryset.none()
            if role not in PRIVILEGED_ROLES:
                return queryset.filter(role__in=PRIVILEGED_ROLES)
        return queryset

    def perform_create(self, serializer):
        """Grant the access, then tell the user by email."""
        if (
            serializer.validated_data["role"] == models.RoleChoices.OWNER
            and self.form.get_role(self.request.user) != models.RoleChoices.OWNER
        ):
            raise drf.exceptions.PermissionDenied(
                _("Only owners of a form can assign other users as owners.")
            )
        access = serializer.save(form_id=self.kwargs["form_id"])
        if access.user and access.user_id != self.request.user.id:
            _send_invitation_email(self.request, access.form_id, access.user.email, access.role)


class InvitationDailyThrottle(MonitoredScopedRateThrottle):
    """Limit the invitations a user sends per day, next to the hourly limit."""

    scope_attr = "daily_throttle_scope"


class InvitationViewSet(
    FormChildMixin,
    drf.mixins.CreateModelMixin,
    drf.mixins.DestroyModelMixin,
    drf.mixins.ListModelMixin,
    drf.mixins.RetrieveModelMixin,
    drf.mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Invitations of people without an account to a form, nested under `/forms/{form_id}/`.

    Owners and administrators manage them. Creating one sends an email (through Celery);
    the invitation becomes an access when the invited person first signs in.
    """

    pagination_class = Pagination
    permission_classes = [permissions.FormAccessPermission]
    serializer_class = serializers.InvitationSerializer
    throttle_scope = "invitation"
    daily_throttle_scope = "invitation_daily"

    def get_throttles(self):
        """Only the creation (which sends an email) is throttled, per user, per hour and day."""
        self.throttle_classes = (
            [MonitoredScopedRateThrottle, InvitationDailyThrottle]
            if self.action == "create"
            else []
        )
        return super().get_throttles()

    def get_serializer_context(self):
        """Add the id of the form to the context of the serializer."""
        context = super().get_serializer_context()
        context["form_id"] = self.kwargs["form_id"]
        return context

    def get_queryset(self):
        """Invitations of the form, only visible to owners and administrators."""
        if getattr(self, "swagger_fake_view", False):  # schema generation has no form
            return models.Invitation.objects.none()
        queryset = (
            models.Invitation.objects.filter(form_id=self.kwargs["form_id"])
            .annotate_user_roles(self.request.user)
            .order_by("-created_at")
        )
        if self.form.get_role(self.request.user) not in PRIVILEGED_ROLES:
            return queryset.none()
        return queryset

    def _check_role(self, serializer):
        """Only owners invite other people as owners."""
        if (
            serializer.validated_data.get("role") == models.RoleChoices.OWNER
            and self.form.get_role(self.request.user) != models.RoleChoices.OWNER
        ):
            raise drf.exceptions.PermissionDenied(
                _("Only owners of a form can invite other users as owners.")
            )

    def perform_create(self, serializer):
        """Save the invitation then send the email."""
        self._check_role(serializer)
        invitation = serializer.save()
        _send_invitation_email(self.request, invitation.form_id, invitation.email, invitation.role)

    def perform_update(self, serializer):
        """Change the role of the invitation."""
        self._check_role(serializer)
        super().perform_update(serializer)


def _send_invitation_email(request, form_id, email, role):
    """Queue the invitation email once the transaction is committed."""
    sender = request.user
    transaction.on_commit(
        lambda: send_invitation_email.delay(
            str(form_id), email, role, str(sender.id), sender.language or settings.LANGUAGE_CODE
        )
    )


class QuestionViewSet(FormChildMixin, viewsets.ModelViewSet):
    """
    Questions of the draft of a form, nested under `/forms/{form_id}/`.

    Writes bump the draft revision of the form, which is returned as `draft_revision`. An
    `If-Match` header holding the revision is optional here (412 `draft_conflict` if outdated).
    """

    pagination_class = None
    permission_classes = [permissions.QuestionPermission]
    serializer_class = serializers.QuestionSerializer
    create_serializer_class = serializers.QuestionCreateSerializer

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


class ResponseViewSet(
    FormChildMixin,
    drf.mixins.ListModelMixin,
    drf.mixins.RetrieveModelMixin,
    drf.mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    Responses of a form, nested under `/forms/{form_id}/`, for the users who have an access.

    - List: `GET /responses/?page=&page_size=&ordering=&submitted_after=&q=`
    - Summary: `GET /responses/summary/`, the aggregates of every question.
    - Texts: `GET /responses/summary/{question_id}/texts/?q=&page=`, every text answer of one
      question, newest first.
    - Delete all: `POST /responses/delete-all/`.
    """

    pagination_class = Pagination
    permission_classes = [permissions.ResponsePermission]
    serializer_class = serializers.ResponseSerializer
    retrieve_serializer_class = serializers.ResponseDetailSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = filters.ResponseFilter

    def get_queryset(self):
        """Responses of the parent form."""
        if getattr(self, "swagger_fake_view", False):  # schema generation has no form
            return models.Response.objects.none()
        return self.form.responses.select_related("form_version")

    def get_serializer_class(self):
        """Use the serializer of the action, if any."""
        serializer_class = getattr(self, f"{self.action}_serializer_class", None)
        return serializer_class or super().get_serializer_class()

    @transaction.atomic
    def perform_destroy(self, instance):
        """Delete the response and update the counter of the form."""
        instance.delete()
        models.Form.objects.filter(pk=self.form.pk).update(
            response_count=F("response_count") - 1, updated_at=timezone.now()
        )
        drive_sync.mark_dirty(self.form.pk)

    @drf.decorators.action(detail=False, methods=["get"])
    def summary(self, request, *args, **kwargs):
        """Aggregate the answers of every question of the form."""
        return drf.response.Response(responses.summarize(self.form))

    @drf.decorators.action(
        detail=False,
        methods=["get"],
        url_path=r"summary/(?P<question_id>[^/.]+)/texts",
        serializer_class=serializers.QuestionTextSerializer,
    )
    def texts(self, request, *args, question_id=None, **kwargs):
        """List every text answer of a question (the summary only has a sample), newest first."""
        column = responses.get_text_column(self.form, question_id)
        if column is None:
            raise drf.exceptions.NotFound()
        if column is False:
            raise drf.exceptions.ValidationError(
                {"question_id": [_("This question does not have text answers.")]}
            )
        queryset = responses.filter_texts(
            self.form, question_id, request.query_params.get("q", "").strip()
        )
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @drf.decorators.action(detail=False, methods=["post"], url_path="delete-all")
    @transaction.atomic
    def delete_all(self, request, *args, **kwargs):
        """Delete every response of the form and reset its counters."""
        self.form.responses.all().delete()
        models.Form.objects.filter(pk=self.form.pk).update(
            response_count=0, last_response_at=None, updated_at=timezone.now()
        )
        drive_sync.mark_dirty(self.form.pk)
        return drf.response.Response(status=204)


class ExportViewSet(FormChildMixin, viewsets.GenericViewSet):
    """Export of the responses of a form, nested under `/forms/{form_id}/`."""

    pagination_class = None
    permission_classes = [permissions.ResponsePermission]
    serializer_class = serializers.ExportSerializer
    throttle_classes = [MonitoredScopedRateThrottle]
    throttle_scope = "export"

    def create(self, request, *args, **kwargs):
        """
        Download the responses in the requested format (`csv`, `xlsx` or `ods`). Past
        `FORMS_EXPORT_ASYNC_THRESHOLD` responses the export is prepared by a worker instead
        (202): the requester gets an email with the link of the download when it is ready.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        export_format = serializer.validated_data["format"]

        if self.form.response_count > settings.FORMS_EXPORT_ASYNC_THRESHOLD:
            export = models.Export.objects.create(
                form=self.form,
                requested_by=request.user,
                format=export_format,
                response_count=self.form.response_count,
                # Replaced when the file is written; bounds the life of a lost or failed export.
                expires_at=timezone.now() + timedelta(hours=settings.FORMS_EXPORT_RETENTION_HOURS),
            )
            transaction.on_commit(lambda: prepare_export.delay(str(export.pk)))
            return drf.response.Response(
                {"id": str(export.pk), "status": export.status}, status=202
            )

        write, content_type = exports.FORMATS[export_format]
        response = HttpResponse(write(self.form), content_type=content_type)
        filename = f"{slugify(self.form.title) or 'responses'}.{export_format}"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @drf.decorators.action(detail=True, methods=["get"])
    def download(self, request, *args, **kwargs):
        """
        The file of an asynchronous export, streamed from the storage. Only the user who
        requested it gets it, while they still may export the responses and before it expires.
        """
        export = get_object_or_404(
            models.Export,
            pk=kwargs["pk"],
            form=self.form,
            requested_by=request.user,
            status=models.ExportStatusChoices.DONE,
            expires_at__gt=timezone.now(),
        )
        try:
            file = default_storage.open(export.file_key, "rb")
        except FileNotFoundError as err:
            raise Http404 from err
        _write, content_type = exports.FORMATS[export.format]
        filename = f"{slugify(self.form.title) or 'responses'}.{export.format}"
        return FileResponse(file, as_attachment=True, filename=filename, content_type=content_type)


class NotificationViewSet(FormChildMixin, viewsets.GenericViewSet):
    """
    The notification subscription of the current user to a form, under `/forms/{form_id}/`:
    `GET|PUT /notifications/me/` with `{mode, include_answers}`.
    """

    pagination_class = None
    permission_classes = [permissions.NotificationPermission]
    serializer_class = serializers.NotificationSubscriptionSerializer

    def get_queryset(self):
        """Subscriptions of the current user."""
        return models.NotificationSubscription.objects.none()

    @drf.decorators.action(detail=False, methods=["get", "put"], url_path="me")
    def subscription(self, request, *args, **kwargs):
        """Read the subscription (`off` if there is none yet) or set it."""
        subscription = models.NotificationSubscription.objects.filter(
            form=self.form, user=request.user
        ).first()
        if request.method == "GET":
            if subscription is None:  # the default: nothing is stored until the user chooses
                subscription = models.NotificationSubscription(form=self.form, user=request.user)
            return drf.response.Response(self.get_serializer(subscription).data)

        if subscription is None:
            subscription = models.NotificationSubscription(form=self.form, user=request.user)
        serializer = self.get_serializer(subscription, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return drf.response.Response(serializer.data)


class UnsubscribeView(drf.views.APIView):
    """
    One-click unsubscribe of a notification mail, authorised by the signed token of its link.
    GET tells what the token is about (the page asks to confirm), POST turns the mails off.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def _get_subscription(self, request):
        subscription_id = notifications.read_unsubscribe_token(request.query_params.get("t", ""))
        subscription = (
            models.NotificationSubscription.objects.select_related("form")
            .filter(pk=subscription_id)
            .first()
            if subscription_id
            else None
        )
        if subscription is None:
            raise drf.exceptions.ValidationError(
                {"t": [ErrorDetail(_("This link is invalid or has expired."), "invalid_token")]}
            )
        return subscription

    def get(self, request):
        """Form title and current mode: nothing changes (mail scanners prefetch links)."""
        subscription = self._get_subscription(request)
        return drf.response.Response(
            {"form_title": subscription.form.title, "mode": subscription.mode}
        )

    def post(self, request):
        """Turn the notifications of the form off for this subscription."""
        subscription = self._get_subscription(request)
        subscription.mode = models.NotificationModeChoices.OFF
        subscription.save(update_fields=["mode", "updated_at"])
        return drf.response.Response(
            {"form_title": subscription.form.title, "mode": subscription.mode}
        )


class ResponseSubmitThrottle(MonitoredScopedRateThrottle):
    """Limit the submissions per client IP."""


class ResponseSubmitFormThrottle(MonitoredScopedRateThrottle):
    """Limit the submissions per form, whoever the respondents are."""

    scope_attr = "form_throttle_scope"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": view.kwargs["slug"]}


class PublicFormViewSet(drf.mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """
    Respondent side of the forms, identified by their slug: no authoring data is exposed, and
    only the current published version of a form that is not in the trash.

    - Retrieve: `GET /public/forms/{slug}/`
    - Submit: `POST /public/forms/{slug}/responses/`
    """

    lookup_field = "slug"
    pagination_class = None
    permission_classes = [AllowAny]
    queryset = models.Form.objects.filter(
        hard_deleted_at__isnull=True,
        deleted_at__isnull=True,
        is_blocked=False,
        current_version__isnull=False,
    ).select_related("current_version")
    serializer_class = serializers.ResponseSubmitSerializer
    # Throttles only apply to the submission, with the scopes set on its action.
    throttle_classes = []
    throttle_scope = None
    form_throttle_scope = None

    def retrieve(self, request, *args, **kwargs):
        """The published schema and whether the user can respond. Unauthorised users only get
        the title: the questions of a restricted form are not for everybody."""
        form = self.get_object()
        schema = form.current_version.schema
        fingerprint = get_client_fingerprint(form, request)
        reason = get_respond_blocker(form, request.user, fingerprint)
        content = {
            "version": form.current_version.number,
            "schema": {"title": schema["title"]}
            if reason in ("login_required", "not_invited", "not_yet_open")
            else schema,
            "can_respond": reason is None,
            "reason": reason,
        }
        if reason == "closed":
            content["closed_message"] = form.settings.closed_message
            # Why: `manual`, `schedule` or `full` (the message is the form's in every case).
            content["closed_reason"] = form.response_state.removeprefix("closed_")
        if reason == "not_yet_open":
            content["opens_at"] = form.opens_at
        if request.user.is_authenticated:
            content["user_email"] = request.user.email
        response = drf.response.Response(content)
        patch_cache_control(response, private=True, max_age=0)
        if (
            schema["settings"]["limit_one_response"]
            and not request.user.is_authenticated
            and not fingerprint
        ):
            # Best-effort "one response" of anonymous respondents: a random id, hashed on submit.
            response.set_cookie(
                RESPONDENT_COOKIE,
                secrets.token_urlsafe(24),
                max_age=RESPONDENT_COOKIE_MAX_AGE,
                path="/api/v1.0/public/",
                secure=request.is_secure(),
                httponly=True,
                samesite="Lax",
            )
        return response

    @drf.decorators.action(
        detail=True,
        methods=["post"],
        url_path="responses",
        url_name="responses",
        # The per-form throttle is applied by the view, once the form is known to be answerable.
        throttle_classes=[ResponseSubmitThrottle],
        throttle_scope="response_submit",
        form_throttle_scope="response_submit_form",
    )
    def submit(self, request, *args, **kwargs):
        """
        Record the answers of a respondent, validated against the current version of the form.
        If they were given for an older version and do not fit the current one: 409.
        """
        form = self.get_object()
        fingerprint = get_client_fingerprint(form, request)
        blocker = get_respond_blocker(form, request.user, fingerprint)
        if blocker:
            raise RESPOND_ERRORS[blocker]()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        version = form.current_version
        settings_ = version.schema["settings"]
        # Bots fill the honeypot: pretend that it worked.
        if not data.get("hp_trap"):
            try:
                answers = clean_answers(version.schema["questions"], data["answers"])
            except AnswersValidationError as err:
                if data["version"] != version.number:
                    raise VersionOutdated() from err
                raise drf.exceptions.ValidationError(
                    {
                        "answers": {
                            question_id: [ErrorDetail(code, code=code)]
                            for question_id, code in err.errors.items()
                        }
                    }
                ) from err
            email = self._get_email(settings_, data)
            hidden = self._get_hidden_values(settings_, data)
            self._check_form_throttle()
            copy_setting = settings_["send_respondent_copy"]
            send_copy = copy_setting == "always" or (copy_setting == "opt_in" and data["send_copy"])
            self._create_response(form, version, answers, email, send_copy, hidden, fingerprint)
        else:
            self._check_form_throttle()
        return drf.response.Response(
            {"confirmation_message": settings_["confirmation_message"]},
            status=drf.status.HTTP_201_CREATED,
        )

    def _check_form_throttle(self):
        """Count the submission against the budget of the form (only valid ones reach here)."""
        throttle = ResponseSubmitFormThrottle()
        if not throttle.allow_request(self.request, self):
            self.throttled(self.request, throttle.wait())

    def _get_hidden_values(self, settings_, data):
        """
        The values of the hidden fields that the published version declares; the other keys
        are dropped and the blank values ignored. A value over 500 characters is rejected
        (`hidden_value_too_long`) rather than truncated, as a cut value is a wrong one.
        """
        declared = settings_.get("hidden_fields", [])
        hidden = {
            key: value for key, value in data.get("hidden", {}).items() if key in declared and value
        }
        too_long = {
            key: [ErrorDetail(_("This value is too long."), code="hidden_value_too_long")]
            for key, value in hidden.items()
            if len(value) > models.MAX_HIDDEN_VALUE_LENGTH
        }
        if too_long:
            raise drf.exceptions.ValidationError({"hidden": too_long})
        return hidden

    def _get_email(self, settings_, data):
        """The email stored with the response: the verified one of the user, or the typed one."""
        if settings_["collect_email"] == "verified":
            return self.request.user.email
        if settings_["collect_email"] == "input":
            if "respondent_email" not in data:
                raise drf.exceptions.ValidationError(
                    {"respondent_email": ErrorDetail(_("This field is required."), "required")}
                )
            return data["respondent_email"]
        return None

    @transaction.atomic
    def _create_response(  # noqa: PLR0913
        self, form, version, answers, email, send_copy=False, hidden=None, fingerprint=None
    ):  # pylint: disable=too-many-arguments,too-many-positional-arguments
        """Store the response with the next number of the form, and update its counters."""
        locked = models.Form.objects.select_for_update().get(pk=form.pk)
        # What was checked before the lock may have changed while waiting for it: the cap on
        # the responses, the form being closed or blocked, a second response of the respondent.
        if not locked.is_open:
            raise RESPOND_ERRORS[
                "not_yet_open" if locked.response_state == "not_yet_open" else "closed"
            ]()
        user = self.request.user
        limited = version.schema["settings"]["limit_one_response"]
        if limited and has_responded(form, user, fingerprint):
            raise RESPOND_ERRORS["already_responded"]()
        last = form.responses.aggregate(last=Max("number"))["last"] or 0
        response = models.Response.objects.create(
            form=form,
            form_version=version,
            respondent=user if user.is_authenticated else None,
            respondent_email=email,
            email_verified=version.schema["settings"]["collect_email"] == "verified",
            answers=answers,
            hidden_values=hidden or {},
            number=last + 1,
            client_fingerprint=fingerprint if limited and not user.is_authenticated else None,
        )
        models.Form.objects.filter(pk=form.pk).update(
            response_count=F("response_count") + 1, last_response_at=timezone.now()
        )
        drive_sync.mark_dirty(form.pk)
        transaction.on_commit(lambda: notify_new_response.delay(str(response.id)))
        if send_copy:
            transaction.on_commit(lambda: send_respondent_receipt.delay(str(response.id)))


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


class DriveConnectionView(drf.views.APIView):
    """
    The Drive connection of the current user: `GET` its state, `DELETE` it (the spreadsheets it
    writes are paused). `GET /drive/connect/?returnTo=` creates it (`DriveConnectView`).
    """

    permission_classes = [permissions.IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        """Nothing exists when the integration is disabled."""
        if not settings.DRIVE_INTEGRATION_ENABLED:
            raise Http404
        super().initial(request, *args, **kwargs)

    def get(self, request):
        """Whether the user connected Drive, and whether the connection still works."""
        connection = models.DriveConnection.objects.filter(user=request.user).first()
        return drf.response.Response(
            serializers.DriveConnectionSerializer(
                {
                    "connected": bool(connection and connection.is_active),
                    "status": connection.status if connection else None,
                    "drive_app_url": settings.DRIVE_APP_URL,
                }
            ).data
        )

    @transaction.atomic
    def delete(self, request):
        """Forget the token; the links it wrote are paused until the user connects again."""
        connection = models.DriveConnection.objects.filter(user=request.user).first()
        if connection is not None:
            if settings.DRIVE_AUTH_MODE == "direct":
                drive_oidc.revoke_refresh_token(connection.refresh_token)
            drive_sync.revoke_connection(connection, request.user, notify=False)
            connection.delete()
        return drf.response.Response(status=204)


class DriveConnectView(DriveConnectionView):
    """
    `GET /drive/connect/?returnTo=`: let Forms write to the Drive of the user, then go back.
    The `fake` mode connects at once; the `direct` mode sends the user to the IdP to consent to
    `offline_access`, and `DriveCallbackView` stores the refresh token.
    """

    SESSION_KEY = "drive_connect"

    @staticmethod
    def safe_return_to(request, return_to):
        """`return_to` if it is a safe place to redirect to, else the default page."""
        allowed_hosts = {request.get_host(), *settings.OIDC_REDIRECT_ALLOWED_HOSTS}
        if return_to and url_has_allowed_host_and_scheme(
            return_to, allowed_hosts, require_https=request.is_secure()
        ):
            return return_to
        return settings.LOGIN_REDIRECT_URL or "/"

    def get(self, request):
        """Connect (fake) or start the consent at the IdP (direct), then redirect."""
        return_to = self.safe_return_to(
            request, request.query_params.get(settings.OIDC_REDIRECT_FIELD_NAME, "")
        )
        if settings.DRIVE_AUTH_MODE == "fake":
            with transaction.atomic():
                models.DriveConnection.objects.update_or_create(
                    user=request.user,
                    defaults={
                        "status": models.DriveConnectionStatusChoices.ACTIVE,
                        "scopes": "fake",
                    },
                )
                drive_sync.resume_revoked_links(request.user)
            return HttpResponseRedirect(return_to)

        url, data = drive_oidc.build_authorization_request(
            request.build_absolute_uri(drive_oidc.CALLBACK_PATH)
        )
        request.session[self.SESSION_KEY] = {**data, "return_to": return_to}
        return HttpResponseRedirect(url)

    def delete(self, request):
        """Only `GET` connects."""
        raise drf.exceptions.MethodNotAllowed(request.method)


class DriveCallbackView(DriveConnectView):
    """
    `GET /drive/callback/?code=&state=`: the IdP sends the user back after the consent. The
    tokens are kept only if they belong to the signed-in user. Failures go back to `returnTo`
    with `drive_error=<code>`.
    """

    def get(self, request):
        """Store the refresh token, resume the paused spreadsheets, and redirect."""
        session_data = request.session.pop(self.SESSION_KEY, None) or {}
        return_to = self.safe_return_to(request, session_data.get("return_to", ""))
        params = request.query_params
        try:
            if (
                settings.DRIVE_AUTH_MODE != "direct"
                or not session_data.get("state")
                or not secrets.compare_digest(str(params.get("state", "")), session_data["state"])
                or params.get("error")
                or not params.get("code")
            ):
                error = (
                    "access_denied"
                    if params.get("error") == "access_denied"
                    else "drive_connect_failed"
                )
                raise drive_oidc.ConsentError(error)
            self.connect(request, params["code"], session_data.get("code_verifier"))
        except drive_oidc.ConsentError as error:
            parts = urlsplit(return_to)
            query = parse_qsl(parts.query) + [("drive_error", error.code)]
            return_to = urlunsplit(parts._replace(query=urlencode(query)))
        return HttpResponseRedirect(return_to)

    @staticmethod
    def connect(request, code, code_verifier):
        """Exchange the code, check the account, and save the connection."""
        data = drive_oidc.exchange_code(
            code, request.build_absolute_uri(drive_oidc.CALLBACK_PATH), code_verifier
        )
        if drive_oidc.fetch_subject(data["access_token"]) != request.user.sub:
            # Signed in as someone else at the IdP: don't leave their offline token alive.
            drive_oidc.revoke_refresh_token(data["refresh_token"])
            raise drive_oidc.ConsentError("drive_wrong_account")
        with transaction.atomic():
            models.DriveConnection.objects.update_or_create(
                user=request.user,
                defaults={
                    "refresh_token": data["refresh_token"],
                    "access_token": data["access_token"],
                    "access_token_expires_at": drive_oidc.token_expiry(data),
                    "scopes": data.get("scope", "")[:255],
                    "status": models.DriveConnectionStatusChoices.ACTIVE,
                },
            )
            drive_sync.resume_revoked_links(request.user)


class DriveSpreadsheetViewSet(FormChildMixin, viewsets.ViewSet):
    """
    The responses spreadsheet of a form in Drive, under `/forms/{form_id}/drive-spreadsheet/`:
    `GET` its status, `POST` create it, `DELETE` unlink it (the file stays in Drive),
    `POST sync/` rewrite it now, `GET file/` download it (`fake` mode only).
    """

    permission_classes = [permissions.DriveSpreadsheetPermission]

    def _get_link(self):
        link = (
            models.DriveSpreadsheetLink.objects.select_related("owner")
            .filter(form=self.form)
            .first()
        )
        if link is None:
            raise drf.exceptions.NotFound()
        return link

    def _respond(self, link, status=200):
        serializer = serializers.DriveSpreadsheetLinkSerializer(
            link, context={"request": self.request}
        )
        return drf.response.Response(serializer.data, status=status)

    def retrieve(self, request, *args, **kwargs):
        """Status of the spreadsheet (404 when the form has none)."""
        return self._respond(self._get_link())

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create the spreadsheet with the Drive connection of the current user."""
        serializer = serializers.DriveSpreadsheetCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not models.DriveConnection.objects.filter(
            user=request.user, status=models.DriveConnectionStatusChoices.ACTIVE
        ).exists():
            raise drf.exceptions.ValidationError(
                ErrorDetail(_("Connect Drive first."), "drive_not_connected")
            )
        # A broken link (file deleted in Drive) is replaced; any other is kept.
        existing = models.DriveSpreadsheetLink.objects.filter(form=self.form).first()
        if existing is not None:
            if existing.status != models.DriveLinkStatusChoices.BROKEN:
                raise drf.exceptions.ValidationError(
                    ErrorDetail(
                        _("This form already has a responses spreadsheet."),
                        "drive_spreadsheet_exists",
                    )
                )
            existing.delete()
        link = models.DriveSpreadsheetLink.objects.create(
            form=self.form,
            owner=request.user,
            file_format=serializer.validated_data["file_format"],
            drive_parent_id=serializer.validated_data.get("parent_id", ""),
            dirty_since=timezone.now(),
        )
        transaction.on_commit(lambda: drive_sync.schedule_sync(self.form.pk, countdown=0))
        return self._respond(link, status=201)

    def destroy(self, request, *args, **kwargs):
        """Stop syncing; the file stays in Drive."""
        self._get_link().delete()
        return drf.response.Response(status=204)

    @drf.decorators.action(detail=False, methods=["post"])
    def sync(self, request, *args, **kwargs):
        """Rewrite the file now, also resuming a paused link."""
        link = self._get_link()
        if link.status == models.DriveLinkStatusChoices.BROKEN:
            raise drf.exceptions.ValidationError(
                ErrorDetail(_("Create a new spreadsheet."), "drive_spreadsheet_broken")
            )
        if not models.DriveConnection.objects.filter(
            user=link.owner, status=models.DriveConnectionStatusChoices.ACTIVE
        ).exists():
            raise drf.exceptions.ValidationError(
                ErrorDetail(
                    _("The owner of the spreadsheet must connect Drive again."),
                    "drive_not_connected",
                )
            )
        models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(
            status=models.DriveLinkStatusChoices.SYNCING,
            consecutive_failures=0,
            dirty_since=link.dirty_since or timezone.now(),
        )
        drive_sync.sync_drive_sheet.delay(str(self.form.pk))
        link.refresh_from_db()
        return self._respond(link)

    @drf.decorators.action(detail=False, methods=["get"])
    def file(self, request, *args, **kwargs):
        """Download the file of the fake Drive (there is no Drive to open it in)."""
        link = self._get_link()
        if settings.DRIVE_AUTH_MODE != "fake" or not link.drive_item_id:
            raise drf.exceptions.NotFound()
        key = FakeDriveClient.get_key(link.drive_item_id)
        if not default_storage.exists(key):
            raise drf.exceptions.NotFound()
        with default_storage.open(key) as file:
            response = HttpResponse(file.read(), content_type=MIMETYPES[link.file_format])
        filename = f"{slugify(self.form.title) or 'responses'}.{link.file_format}"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
