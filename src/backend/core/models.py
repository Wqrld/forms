"""
Declare and configure the models for the forms core application
"""

# pylint: disable=too-many-lines

import secrets
import uuid
from datetime import timedelta
from typing import Annotated, ClassVar, Literal

from django.conf import settings
from django.contrib.auth import models as auth_models
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.core import mail, validators
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _

from django_pydantic_field import SchemaField
from lasuite.drf.models.choices import (
    PRIVILEGED_ROLES,
    LinkReachChoices,
    LinkRoleChoices,
    RoleChoices,
)
from pydantic import BaseModel as PydanticBaseModel
from pydantic import Field, StringConstraints, field_validator
from timezone_field import TimeZoneField

from core.fields import EncryptedTextField
from core.keys import KEY_MAX_LENGTH, KEY_PATTERN, PLACEHOLDER_KEY_RE, generate_key
from core.questions import QUESTION_TYPES, get_question_type, question_type_choices

# Version of the question type schemas, stored on each FormVersion (see doc 03).
CURRENT_SCHEMA_VERSION = "v1"


class DuplicateEmailError(Exception):
    """Raised when an email is already associated with a pre-existing user."""

    def __init__(self, message=None, email=None):
        """Set message and email to describe the exception."""
        self.message = message
        self.email = email
        super().__init__(self.message)


class BaseModel(models.Model):
    """
    Serves as an abstract base model for other models, ensuring that records are validated
    before saving as Django doesn't do it by default.

    Includes fields common to all models: a UUID primary key and creation/update timestamps.
    """

    id = models.UUIDField(
        verbose_name=_("id"),
        help_text=_("primary key for the record as UUID"),
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    created_at = models.DateTimeField(
        verbose_name=_("created on"),
        help_text=_("date and time at which a record was created"),
        auto_now_add=True,
        editable=False,
    )
    updated_at = models.DateTimeField(
        verbose_name=_("updated on"),
        help_text=_("date and time at which a record was last updated"),
        auto_now=True,
        editable=False,
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """Call `full_clean` before saving."""
        self.full_clean()
        super().save(*args, **kwargs)


class UserManager(auth_models.UserManager):
    """Custom manager for User model with additional methods."""

    def get_user_by_sub_or_email(self, sub, email):
        """Fetch existing user by sub or email."""
        try:
            return self.get(sub=sub)
        except self.model.DoesNotExist as err:
            if not email:
                return None

            if settings.OIDC_FALLBACK_TO_EMAIL_FOR_IDENTIFICATION:
                try:
                    return self.get(email__iexact=email)
                except self.model.DoesNotExist:
                    pass
            elif (
                self.filter(email__iexact=email).exists()
                and not settings.OIDC_ALLOW_DUPLICATE_EMAILS
            ):
                raise DuplicateEmailError(
                    _(
                        "We couldn't find a user with this sub but the email is already "
                        "associated with a registered user."
                    )
                ) from err
        return None


class User(AbstractBaseUser, BaseModel, auth_models.PermissionsMixin):
    """User model to work with OIDC only authentication."""

    sub_validator = validators.RegexValidator(
        regex=r"^[\w.@+-:]+\Z",
        message=_(
            "Enter a valid sub. This value may contain only letters, "
            "numbers, and @/./+/-/_/: characters."
        ),
    )

    sub = models.CharField(
        _("sub"),
        help_text=_(
            "Required. 255 characters or fewer. Letters, numbers, and @/./+/-/_/: characters only."
        ),
        max_length=255,
        unique=True,
        validators=[sub_validator],
        blank=True,
        null=True,
    )

    full_name = models.CharField(_("full name"), max_length=100, null=True, blank=True)
    short_name = models.CharField(_("short name"), max_length=100, null=True, blank=True)

    email = models.EmailField(_("identity email address"), blank=True, null=True)

    # Unlike the "email" field which stores the email coming from the OIDC token, this field
    # stores the email used by staff users to login to the admin site
    admin_email = models.EmailField(_("admin email address"), unique=True, blank=True, null=True)

    language = models.CharField(
        max_length=10,
        choices=settings.LANGUAGES,
        default=None,
        verbose_name=_("language"),
        help_text=_("The language in which the user wants to see the interface."),
        null=True,
        blank=True,
    )
    timezone = TimeZoneField(
        choices_display="WITH_GMT_OFFSET",
        use_pytz=False,
        default=settings.TIME_ZONE,
        help_text=_("The timezone in which the user wants to see times."),
    )
    is_device = models.BooleanField(
        _("device"),
        default=False,
        help_text=_("Whether the user is a device or a real user."),
    )
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Whether the user can log into this admin site."),
    )
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Whether this user should be treated as active. "
            "Unselect this instead of deleting accounts."
        ),
    )

    claims = models.JSONField(
        blank=True,
        default=dict,
        help_text=_("Claims from the OIDC token."),
    )

    last_release_note_seen = models.CharField(
        _("last release note seen"),
        max_length=85,
        blank=True,
        null=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "admin_email"
    REQUIRED_FIELDS = []

    class Meta:
        db_table = "forms_user"
        verbose_name = _("user")
        verbose_name_plural = _("users")
        indexes = [
            # Speeds up the trigram search of the users list
            GinIndex(fields=["email"], name="user_email_trgm_idx", opclasses=["gin_trgm_ops"]),
        ]

    def __str__(self):
        return self.email or self.admin_email or str(self.id)

    def save(self, *args, **kwargs):
        """If it's a new user, give them access to the forms they were invited to."""
        is_adding = self._state.adding

        super().save(*args, **kwargs)

        if is_adding:
            self._convert_valid_invitations()

    def _convert_valid_invitations(self):
        """Convert valid invitations to form accesses. Expired invitations are ignored."""
        if not self.email:
            return

        valid_invitations = list(
            Invitation.objects.filter(
                email__iexact=self.email,
                created_at__gte=(
                    timezone.now() - timedelta(seconds=settings.INVITATION_VALIDITY_DURATION)
                ),
            )
        )
        if not valid_invitations:
            return

        FormAccess.objects.bulk_create(
            [
                FormAccess(user=self, form_id=invitation.form_id, role=invitation.role)
                for invitation in valid_invitations
            ]
        )
        Invitation.objects.filter(
            pk__in=[invitation.pk for invitation in valid_invitations]
        ).delete()

    def email_user(self, subject, message, from_email=None, **kwargs):
        """Email this user."""
        if not self.email:
            raise ValueError("User has no email address.")
        mail.send_mail(subject, message, from_email, [self.email], **kwargs)

    @cached_property
    def teams(self):
        """
        Get list of teams in which the user is, as a list of strings.
        Must be cached if retrieved remotely.
        """
        return []


def generate_slug():
    """Random URL-safe identifier of the public respond link (`/f/{slug}`)."""
    return secrets.token_urlsafe(9)


def get_trashbin_cutoff():
    """Oldest `deleted_at` of a trashed form that can still be restored."""
    return timezone.now() - timedelta(days=settings.TRASHBIN_CUTOFF_DAYS)


def default_title():
    """Title of a new form, translated in the language of the request."""
    return str(_("Untitled form"))


class FormStatusChoices(models.TextChoices):
    """Lifecycle of a form."""

    DRAFT = "draft", _("Draft")  # never published
    PUBLISHED = "published", _("Published")
    CLOSED = "closed", _("Closed")


MAX_HIDDEN_FIELDS = 20
MAX_HIDDEN_VALUE_LENGTH = 500
MAX_SETTINGS_TEXT_LENGTH = 5000


class FormSettings(PydanticBaseModel):
    """Per-form settings (P1 subset, see doc 03). Stored as JSON on `Form.settings`."""

    schema_version: int = 1
    collect_email: Literal["none", "verified", "input"] = "none"
    send_respondent_copy: Literal["off", "opt_in", "always"] = "off"
    limit_one_response: bool = False
    confirmation_message: str = Field(default="", max_length=MAX_SETTINGS_TEXT_LENGTH)
    allow_submit_another: bool = True
    closed_message: str = Field(default="", max_length=MAX_SETTINGS_TEXT_LENGTH)
    privacy_notice: str = Field(default="", max_length=MAX_SETTINGS_TEXT_LENGTH)
    # Keys captured from the URL (`?h.<key>=…`) and stored with each response.
    hidden_fields: list[
        Annotated[str, StringConstraints(pattern=KEY_PATTERN, max_length=KEY_MAX_LENGTH)]
    ] = Field(default_factory=list)

    @field_validator("hidden_fields")
    @classmethod
    def check_hidden_fields(cls, keys):
        """At most 20 distinct keys."""
        if len(keys) > MAX_HIDDEN_FIELDS:
            raise ValueError(f"At most {MAX_HIDDEN_FIELDS} hidden fields.")
        if len(set(keys)) != len(keys):
            raise ValueError("Hidden fields must be unique.")
        return keys

    # The subset frozen in a FormVersion: what the respondent page and submit need.
    RESPONDENT_FIELDS: ClassVar[frozenset[str]] = frozenset(
        {
            "collect_email",
            "send_respondent_copy",
            "limit_one_response",
            "confirmation_message",
            "allow_submit_another",
            "privacy_notice",
            "hidden_fields",
        }
    )

    def respondent_subset(self):
        """Settings that are published with a version."""
        return self.model_dump(include=self.RESPONDENT_FIELDS)


class AnnotateUserRoleQuerySetMixin:
    """Mixin to use in a QuerySet to add user_roles annotation."""

    # Lookup of the form id from the queryset model: "pk" on forms, "form_id" on related models.
    form_id_property = "pk"

    def annotate_user_roles(self, user):
        """Annotate queryset with the roles of the current user on the form."""
        output_field = ArrayField(base_field=models.CharField())

        if user.is_authenticated:
            user_roles_subquery = FormAccess.objects.filter(
                models.Q(user=user) | models.Q(team__in=user.teams),
                form_id=models.OuterRef(self.form_id_property),
            ).values_list("role", flat=True)

            return self.annotate(
                user_roles=models.Func(
                    user_roles_subquery, function="ARRAY", output_field=output_field
                )
            )

        return self.annotate(user_roles=models.Value([], output_field=output_field))


class FormQuerySet(AnnotateUserRoleQuerySetMixin, models.QuerySet):
    """Custom queryset for Form model."""

    def annotate_is_favorite(self, user):
        """Annotate the queryset with the favorite status for the current user."""
        if user.is_authenticated:
            return self.annotate(
                is_favorite=models.Exists(
                    FormFavorite.objects.filter(form_id=models.OuterRef("pk"), user=user)
                )
            )
        return self.annotate(is_favorite=models.Value(False))


class Form(BaseModel):  # pylint: disable=too-many-instance-attributes
    """A form: the editable draft (title, questions, settings) and its sharing configuration."""

    title = models.CharField(_("title"), max_length=255, default=default_title)
    description = models.TextField(_("description"), blank=True)
    creator = models.ForeignKey(User, on_delete=models.RESTRICT, related_name="created_forms")
    slug = models.CharField(
        _("slug"),
        max_length=16,
        unique=True,
        default=generate_slug,
        help_text=_("Random identifier of the public respond link."),
    )
    status = models.CharField(
        max_length=20, choices=FormStatusChoices.choices, default=FormStatusChoices.DRAFT
    )
    accepting_responses = models.BooleanField(_("accepting responses"), default=True)
    # The schedule and the cap are live settings (like `accepting_responses`): they apply to the
    # published form at once and are not part of the draft nor of the versions.
    opens_at = models.DateTimeField(_("opens at"), null=True, blank=True)
    closes_at = models.DateTimeField(_("closes at"), null=True, blank=True)
    max_responses = models.PositiveIntegerField(
        _("maximum number of responses"),
        null=True,
        blank=True,
        validators=[validators.MinValueValidator(1)],
        help_text=_("The form closes when it received this many responses."),
    )
    # Set by operators (admin) on abuse: the respondent side behaves as if the form did not exist.
    is_blocked = models.BooleanField(
        _("blocked"), default=False, help_text=_("Disabled by an administrator (abuse).")
    )
    # Who can respond (the editing side is `link_reach`/`link_role` and the accesses).
    response_reach = models.CharField(
        max_length=20, choices=LinkReachChoices.choices, default=LinkReachChoices.PUBLIC
    )
    link_reach = models.CharField(
        max_length=20, choices=LinkReachChoices.choices, default=LinkReachChoices.RESTRICTED
    )
    link_role = models.CharField(
        max_length=20, choices=LinkRoleChoices.choices, default=LinkRoleChoices.READER
    )
    settings = SchemaField(FormSettings, default=FormSettings)
    current_version = models.ForeignKey(
        "FormVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Incremented on each editor save, for optimistic concurrency (`If-Match`).
    draft_revision = models.PositiveIntegerField(default=0)
    has_unpublished_changes = models.BooleanField(default=True)
    response_count = models.PositiveIntegerField(default=0)
    last_response_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(_("deleted at"), null=True, blank=True)
    hard_deleted_at = models.DateTimeField(_("hard deleted at"), null=True, blank=True)
    duplicated_from = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="duplicates"
    )

    objects = FormQuerySet.as_manager()

    class Meta:
        db_table = "forms_form"
        ordering = ("-created_at",)
        verbose_name = _("form")
        verbose_name_plural = _("forms")

    def __str__(self):
        return self.title

    # Sharing

    def get_role(self, user):
        """Return the role a user has on the form, from an explicit access."""
        if not user.is_authenticated:
            return None

        try:
            roles = self.user_roles or []
        except AttributeError:
            roles = FormAccess.objects.filter(
                models.Q(user=user) | models.Q(team__in=user.teams), form=self
            ).values_list("role", flat=True)

        return RoleChoices.max(*roles)

    @property
    def link_definition(self):
        """Returns link reach/role as a definition in dictionary format."""
        return {"link_reach": self.link_reach, "link_role": self.link_role}

    def get_abilities(self, user):
        """Compute and return abilities for a given user on the form."""
        role = self.get_role(user)
        is_owner = role == RoleChoices.OWNER
        is_deleted = self.deleted_at is not None
        is_owner_or_admin = role in PRIVILEGED_ROLES

        has_access_role = bool(role) and not is_deleted
        link_select_options = (
            LinkReachChoices.get_select_options(LinkReachChoices.RESTRICTED, None)
            if has_access_role
            else {}
        )

        # The edit link can grant a higher role than the explicit access (or one to a stranger).
        if self.link_reach == LinkReachChoices.PUBLIC or (
            self.link_reach == LinkReachChoices.AUTHENTICATED and user.is_authenticated
        ):
            role = RoleChoices.max(role, self.link_role)

        can_get = bool(role) and not is_deleted
        can_manage = is_owner_or_admin and not is_deleted
        can_update = role in (RoleChoices.EDITOR, *PRIVILEGED_ROLES) and not is_deleted

        return {
            "accesses_manage": can_manage,
            "accesses_view": has_access_role,
            "destroy": can_manage,
            # The spreadsheet holds the responses: an explicit access is needed, as for exports.
            "drive_link_manage": can_update and has_access_role,
            "duplicate": can_get and user.is_authenticated,
            "favorite": can_get and user.is_authenticated,
            "hard_delete": is_owner,
            "invite_owner": is_owner and not is_deleted,
            "link_configuration": can_manage,
            "link_select_options": link_select_options,
            "notifications_subscribe": can_get and user.is_authenticated,
            "partial_update": can_update,
            "publish": can_update,
            "responses_delete": can_manage,
            # Responses hold personal data: never granted by the edit link alone.
            "responses_export": has_access_role,
            "responses_list": has_access_role,
            "restore": is_owner,
            "retrieve": can_get or is_owner,
            "toggle_accepting": can_update,
            "update": can_update,
            "version_restore": can_update,
            "versions_list": can_get,
        }

    @property
    def effective_response_reach(self):
        """The reach that applies: `public` is downgraded when the operator forbids it."""
        if (
            self.response_reach == LinkReachChoices.PUBLIC
            and not settings.FORMS_ALLOW_PUBLIC_RESPONSES
        ):
            return LinkReachChoices.AUTHENTICATED
        return self.response_reach

    @property
    def response_limit(self):
        """The effective cap on the responses: the lowest of the form's and the operator's."""
        limits = [
            limit
            for limit in (self.max_responses, settings.FORMS_MAX_RESPONSES_PER_FORM)
            if limit is not None
        ]
        return min(limits) if limits else None

    @property
    def is_full(self):
        """Whether the form received as many responses as its limit (form or operator)."""
        limit = self.response_limit
        return limit is not None and self.response_count >= limit

    @property
    def response_state(self):
        """
        The effective state of the form for respondents, computed from the clock and the
        counters (nothing is stored): `draft` (never published), `closed_manual` (switched
        off, closed, deleted or blocked), `not_yet_open`, `closed_schedule`, `closed_full`
        or `open`. The manual switch wins over the schedule, which wins over the limit.
        """
        if self.status == FormStatusChoices.DRAFT:
            return "draft"
        if (
            self.deleted_at
            or self.is_blocked
            or self.status != FormStatusChoices.PUBLISHED
            or not self.accepting_responses
        ):
            return "closed_manual"
        now = timezone.now()
        if self.opens_at and now < self.opens_at:
            return "not_yet_open"
        if self.closes_at and now >= self.closes_at:
            return "closed_schedule"
        if self.is_full:
            return "closed_full"
        return "open"

    @property
    def is_open(self):
        """Whether the form is published and takes responses, whoever the respondent is."""
        return self.response_state == "open"

    def reach_allows(self, user):
        """Whether the user is among the people who may respond (open or not)."""
        reach = self.effective_response_reach
        if reach == LinkReachChoices.PUBLIC:
            return True
        if not user.is_authenticated:
            return False
        if reach == LinkReachChoices.AUTHENTICATED:
            return True
        # Restricted: collaborators only (a respondent allow-list comes later).
        return FormAccess.objects.filter(
            models.Q(user=user) | models.Q(team__in=user.teams), form=self
        ).exists()

    def can_respond(self, user):
        """Whether the user may submit a response right now."""
        return self.is_open and self.reach_allows(user)

    # Trash

    def soft_delete(self):
        """Move the form to the trash."""
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at", "updated_at"])

    def restore(self):
        """Take the form out of the trash, as long as it is not past the retention period."""
        if self.deleted_at is None:
            raise ValidationError(_("This form is not deleted."), code="form_restore_not_deleted")
        if self.deleted_at < get_trashbin_cutoff():
            raise ValidationError(
                _("This form was permanently deleted and cannot be restored."),
                code="form_restore_hard_deleted",
            )
        self.deleted_at = None
        self.save(update_fields=["deleted_at", "updated_at"])

    def hard_delete(self):
        """Mark a trashed form as permanently deleted (hidden for good, purged later)."""
        if self.deleted_at is None:
            raise ValidationError(
                _("Only a deleted form can be permanently deleted."),
                code="form_hard_delete_not_deleted",
            )
        self.hard_deleted_at = timezone.now()
        self.save(update_fields=["hard_deleted_at", "updated_at"])

    # Duplication

    @transaction.atomic
    def duplicate(self, user):
        """Copy the draft (settings and questions, never accesses nor responses) for `user`."""
        title = str(_("Copy of %(title)s") % {"title": self.title})[:255]
        copy = Form.objects.create(
            title=title,
            description=self.description,
            creator=user,
            response_reach=self.response_reach,
            settings=self.settings,
            duplicated_from=self,
        )
        FormAccess.objects.create(form=copy, user=user, role=RoleChoices.OWNER)
        NotificationSubscription.objects.create(form=copy, user=user, mode="each")
        Question.objects.bulk_create(
            Question(
                form=copy,
                key=question.key,
                position=question.position,
                type=question.type,
                title=question.title,
                description=question.description,
                required=question.required,
                config=question.config,
                validation=question.validation,
            )
            for question in self.questions.all()
        )
        return copy

    # Draft & publication

    def mark_draft_changed(self):
        """Record an editor change: bump the draft revision and flag unpublished changes."""
        Form.objects.filter(pk=self.pk).update(
            draft_revision=models.F("draft_revision") + 1, has_unpublished_changes=True
        )
        self.refresh_from_db(fields=["draft_revision", "has_unpublished_changes"])

    def set_question_order(self, question_ids):
        """Rewrite the positions of the draft questions in the given order (no revision bump)."""
        questions = list(self.questions.filter(pk__in=question_ids))
        rank = {pk: position for position, pk in enumerate(question_ids)}
        for question in questions:
            question.position = rank[question.pk]
        Question.objects.bulk_update(questions, ["position"])

    def build_schema(self):
        """Serialise the draft: what a FormVersion freezes."""
        return {
            "title": self.title,
            "description": self.description,
            "settings": self.settings.respondent_subset(),
            "questions": [question.to_schema() for question in self.questions.all()],
        }

    @transaction.atomic
    def publish(self, user):
        """
        Freeze the draft in a new immutable FormVersion and make it the current one.
        Raise ValidationError if there is nothing to publish.
        """
        # Serialise concurrent publications of the same form.
        Form.objects.select_for_update().get(pk=self.pk)
        self.refresh_from_db()
        if self.current_version_id and not self.has_unpublished_changes:
            raise ValidationError(_("There is nothing to publish."), code="form_nothing_to_publish")

        last_number = self.versions.aggregate(last=models.Max("number"))["last"] or 0
        version = FormVersion.objects.create(
            form=self,
            number=last_number + 1,
            schema_version=CURRENT_SCHEMA_VERSION,
            schema=self.build_schema(),
            published_by=user,
        )
        self.current_version = version
        self.status = FormStatusChoices.PUBLISHED
        self.has_unpublished_changes = False
        self.save(update_fields=["current_version", "status", "has_unpublished_changes"])
        return version

    @transaction.atomic
    def restore_version(self, version):
        """Copy a published version back into the draft (it is not published)."""
        schema = version.schema
        self.title = schema["title"]
        self.description = schema["description"]
        self.settings = self.settings.model_copy(update=schema["settings"])
        self.draft_revision += 1
        self.has_unpublished_changes = version.pk != self.current_version_id
        self.save(
            update_fields=[
                "title",
                "description",
                "settings",
                "draft_revision",
                "has_unpublished_changes",
            ]
        )

        # Question ids are stable across versions, so answers keep matching.
        self.questions.all().delete()
        Question.objects.bulk_create(
            Question(
                id=item["id"],
                key=item.get("key"),
                form=self,
                position=position,
                type=item["type"],
                title=item["title"],
                description=item["description"],
                required=item["required"],
                config=item["config"],
                validation=item["validation"],
            )
            for position, item in enumerate(schema["questions"])
        )
        # Versions published before keys existed: give their questions one.
        for question in self.questions.filter(key__isnull=True):
            if get_question_type(question.type).answerable:
                Question.objects.filter(pk=question.pk).update(key=question.generate_key())

    def discard_changes(self):
        """Throw the draft away and go back to the last published version."""
        if not self.current_version_id:
            raise ValidationError(
                _("This form has never been published."), code="form_never_published"
            )
        self.restore_version(self.current_version)


class Question(BaseModel):
    """A question of the draft. Its id is stable across versions: answers are keyed by it."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="questions")
    position = models.PositiveIntegerField(_("position"), default=0)
    type = models.CharField(_("type"), max_length=32, choices=question_type_choices())
    title = models.TextField(_("title"), blank=True)
    description = models.TextField(_("description"), blank=True)
    required = models.BooleanField(_("required"), default=False)
    config = models.JSONField(_("config"), default=dict, blank=True)
    validation = models.JSONField(_("validation"), null=True, blank=True)
    # Stable human-readable name, unique in the form: `?p.<key>=…` pre-fills the question.
    key = models.CharField(_("key"), max_length=KEY_MAX_LENGTH, null=True, blank=True)

    class Meta:
        db_table = "forms_question"
        ordering = ("position", "created_at")
        indexes = [models.Index(fields=["form", "position"], name="question_form_position_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["form", "key"],
                condition=models.Q(key__isnull=False),
                name="unique_question_key",
                violation_error_message=_("This key is already used in this form."),
            ),
        ]
        verbose_name = _("question")
        verbose_name_plural = _("questions")

    def __str__(self):
        return self.title or self.type

    def save(self, *args, **kwargs):
        """Give the question a key if it needs one, and flag the form draft as changed."""
        if not self.key and self.type in QUESTION_TYPES and get_question_type(self.type).answerable:
            self.key = self.generate_key()
            if (update_fields := kwargs.get("update_fields")) is not None:
                kwargs["update_fields"] = {*update_fields, "key"}
        super().save(*args, **kwargs)
        self.form.mark_draft_changed()

    def generate_key(self):
        """A key from the title, free in the form."""
        taken = Question.objects.filter(form_id=self.form_id, key__isnull=False)
        if self.pk:
            taken = taken.exclude(pk=self.pk)
        return generate_key(self.title, set(taken.values_list("key", flat=True)))

    def key_for_new_title(self, title):
        """
        The key to use once the title becomes `title`, or None to keep the current one.

        A key generated from an empty title (`question_3`) is a placeholder: it follows the first
        real title, as long as no published version has frozen it. Any other key is stable.
        """
        if not title.strip() or not self.key or not PLACEHOLDER_KEY_RE.match(self.key):
            return None
        version = self.form.current_version
        if version and any(
            item["id"] == str(self.id) and item.get("key") == self.key
            for item in version.schema["questions"]
        ):
            return None
        new_key = generate_key(
            title,
            set(
                Question.objects.filter(form_id=self.form_id, key__isnull=False)
                .exclude(pk=self.pk)
                .values_list("key", flat=True)
            ),
        )
        return None if new_key == self.key else new_key

    def delete(self, *args, **kwargs):
        """Flag the form draft as changed."""
        result = super().delete(*args, **kwargs)
        self.form.mark_draft_changed()
        return result

    def clean(self):
        """Validate and normalise the config and validation rule with the type registry."""
        super().clean()
        if self.type not in QUESTION_TYPES:  # reported by the field validation
            return
        question_type = get_question_type(self.type)
        errors = {}
        try:
            self.config = question_type.clean_config(self.config)
        except ValueError as err:
            errors["config"] = str(err)
        try:
            self.validation = question_type.clean_validation(self.validation)
        except ValueError as err:
            errors["validation"] = str(err)
        if errors:
            raise ValidationError(errors)

    def to_schema(self):
        """Serialise the question as stored in a FormVersion."""
        return {
            "id": str(self.id),
            "key": self.key,
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "required": self.required,
            "config": self.config,
            "validation": self.validation,
        }


class FormVersion(BaseModel):
    """An immutable snapshot of a form, created when the author publishes."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField(_("number"))
    schema_version = models.CharField(max_length=16, default=CURRENT_SCHEMA_VERSION)
    schema = models.JSONField(_("schema"))
    published_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "forms_form_version"
        ordering = ("-number",)
        verbose_name = _("form version")
        verbose_name_plural = _("form versions")
        constraints = [
            models.UniqueConstraint(
                fields=["form", "number"],
                name="unique_form_version_number",
                violation_error_message=_("This version number already exists for this form."),
            ),
        ]

    def __str__(self):
        return f"{self.form!s} v{self.number:d}"

    def save(self, *args, **kwargs):
        """Versions are immutable once created."""
        if not self._state.adding:
            raise RuntimeError("A published form version cannot be modified.")
        super().save(*args, **kwargs)


class Response(BaseModel):
    """A submission, answered against a given version of a form."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="responses")
    # RESTRICT: a version with responses cannot be deleted alone, but goes with its form.
    form_version = models.ForeignKey(
        FormVersion, on_delete=models.RESTRICT, related_name="responses"
    )
    respondent = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="responses"
    )
    respondent_email = models.EmailField(_("respondent email"), null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    # {question id: value}, value shapes are defined by the question type registry.
    answers = models.JSONField(_("answers"), default=dict, blank=True)
    # {hidden field key: text}, from `?h.<key>=…`, only keys of `FormSettings.hidden_fields`.
    hidden_values = models.JSONField(_("hidden values"), default=dict, blank=True)
    submitted_at = models.DateTimeField(default=timezone.now)
    number = models.PositiveIntegerField(_("number"), help_text=_("Sequence number in the form."))
    # Hash of a cookie id: best-effort "one response" for anonymous respondents. Never an IP.
    client_fingerprint = models.CharField(max_length=64, null=True, blank=True)

    class Meta:
        db_table = "forms_response"
        ordering = ("-submitted_at",)
        verbose_name = _("response")
        verbose_name_plural = _("responses")
        indexes = [
            models.Index(fields=["form", "-submitted_at"], name="response_form_submitted_idx"),
            GinIndex(fields=["answers"], name="response_answers_gin", opclasses=["jsonb_path_ops"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["form", "number"],
                name="unique_response_number",
                violation_error_message=_("This response number already exists in this form."),
            ),
        ]

    def __str__(self):
        return f"Response #{self.number:d} to {self.form!s}"

    def clean(self):
        """The response must belong to a version of its own form."""
        super().clean()
        if self.form_version_id and self.form_version.form_id != self.form_id:
            raise ValidationError({"form_version": _("This version belongs to another form.")})


class LinkTrace(BaseModel):
    """
    Relation model to trace accesses to a form via the edit link by a logged-in user.
    This is necessary to show the form in the user's list of forms even
    though the user does not have a role on the form.
    """

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="link_traces")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="link_traces")

    class Meta:
        db_table = "forms_link_trace"
        verbose_name = _("Form/user link trace")
        verbose_name_plural = _("Form/user link traces")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "form"],
                name="unique_link_trace_form_user",
                violation_error_message=_("A link trace already exists for this form/user."),
            ),
        ]

    def __str__(self):
        return f"{self.user!s} trace on form {self.form!s}"


class FormFavorite(BaseModel):
    """Relation model to store a user's favorite forms."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="favorited_by_users")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorite_forms")

    class Meta:
        db_table = "forms_form_favorite"
        verbose_name = _("Form favorite")
        verbose_name_plural = _("Form favorites")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "form"],
                name="unique_form_favorite_user",
                violation_error_message=_(
                    "This form is already targeted by a favorite relation instance "
                    "for the same user."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.user!s} favorite on form {self.form!s}"


class FormAccessQuerySet(AnnotateUserRoleQuerySetMixin, models.QuerySet):
    """Custom queryset for FormAccess model."""

    form_id_property = "form_id"


class FormAccess(BaseModel):
    """Relation model to give access to a form for a user or a team with a role."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="accesses")
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    team = models.CharField(max_length=100, blank=True)
    role = models.CharField(max_length=20, choices=RoleChoices.choices, default=RoleChoices.READER)

    objects = FormAccessQuerySet.as_manager()

    class Meta:
        db_table = "forms_form_access"
        ordering = ("-created_at",)
        verbose_name = _("Form/user relation")
        verbose_name_plural = _("Form/user relations")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "form"],
                condition=models.Q(user__isnull=False),  # Exclude null users
                name="unique_form_user",
                violation_error_message=_("This user is already in this form."),
            ),
            models.UniqueConstraint(
                fields=["team", "form"],
                condition=models.Q(team__gt=""),  # Exclude empty string teams
                name="unique_form_team",
                violation_error_message=_("This team is already in this form."),
            ),
            models.CheckConstraint(
                condition=models.Q(user__isnull=False, team="")
                | models.Q(user__isnull=True, team__gt=""),
                name="check_form_access_either_user_or_team",
                violation_error_message=_("Either user or team must be set, not both."),
            ),
        ]

    def __str__(self):
        return f"{self.user!s} is {self.role:s} in form {self.form!s}"

    @property
    def target_key(self):
        """Get a unique key for the actor targeted by the access, without possible conflict."""
        return f"user:{self.user_id!s}" if self.user_id else f"team:{self.team:s}"

    def get_role(self, user):
        """Return the role a user has on the form related to this access."""
        if not user.is_authenticated:
            return None

        try:
            roles = self.user_roles or []
        except AttributeError:
            roles = FormAccess.objects.filter(
                models.Q(user=user) | models.Q(team__in=user.teams), form_id=self.form_id
            ).values_list("role", flat=True)

        return RoleChoices.max(*roles)

    def get_abilities(self, user):
        """Compute and return abilities for a given user on the form access."""
        user_role = self.get_role(user)
        is_owner_or_admin = user_role in PRIVILEGED_ROLES

        if self.role == RoleChoices.OWNER:
            # The last owner can neither be removed nor demoted.
            can_delete = (
                user_role == RoleChoices.OWNER
                and FormAccess.objects.filter(form_id=self.form_id, role=RoleChoices.OWNER).count()
                > 1
            )
            set_role_to = RoleChoices.values if can_delete else []
        else:
            can_delete = is_owner_or_admin
            set_role_to = []
            if is_owner_or_admin:
                set_role_to.extend([RoleChoices.READER, RoleChoices.EDITOR, RoleChoices.ADMIN])
            if user_role == RoleChoices.OWNER:
                set_role_to.append(RoleChoices.OWNER)

        return {
            "destroy": can_delete,
            "update": bool(set_role_to) and is_owner_or_admin,
            "partial_update": bool(set_role_to) and is_owner_or_admin,
            "retrieve": bool(self.user_id and self.user_id == user.id) or is_owner_or_admin,
            "set_role_to": set_role_to,
        }


class InvitationQuerySet(AnnotateUserRoleQuerySetMixin, models.QuerySet):
    """Custom queryset for Invitation model."""

    form_id_property = "form_id"


class Invitation(BaseModel):
    """User invitation to a form."""

    email = models.EmailField(_("email address"), null=False, blank=False)
    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="invitations")
    role = models.CharField(max_length=20, choices=RoleChoices.choices, default=RoleChoices.READER)
    issuer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="invitations", blank=True, null=True
    )

    objects = InvitationQuerySet.as_manager()

    class Meta:
        db_table = "forms_invitation"
        verbose_name = _("Form invitation")
        verbose_name_plural = _("Form invitations")
        constraints = [
            models.UniqueConstraint(
                fields=["email", "form"],
                name="email_and_form_unique_together",
            )
        ]

    def __str__(self):
        return f"{self.email} invited to {self.form}"

    def clean(self):
        """Validate fields."""
        super().clean()

        # Check if an identity already exists for the provided email
        if (
            User.objects.filter(email__iexact=self.email).exists()
            and not settings.OIDC_ALLOW_DUPLICATE_EMAILS
        ):
            raise ValidationError(
                {
                    "email": ValidationError(
                        "This email is already associated to a registered user.",
                        code="invitation_email_already_registered",
                    )
                }
            )

    @property
    def is_expired(self):
        """Calculate if invitation is still valid or has expired."""
        if not self.created_at:
            return None

        validity_duration = timedelta(seconds=settings.INVITATION_VALIDITY_DURATION)
        return timezone.now() > (self.created_at + validity_duration)

    def get_role(self, user):
        """Return the role a user has on the form related to this invitation."""
        if not user.is_authenticated:
            return None

        try:
            roles = self.user_roles or []
        except AttributeError:
            roles = FormAccess.objects.filter(
                models.Q(user=user) | models.Q(team__in=user.teams), form_id=self.form_id
            ).values_list("role", flat=True)

        return RoleChoices.max(*roles)

    def get_abilities(self, user):
        """Compute and return abilities for a given user."""
        is_owner_or_admin = self.get_role(user) in PRIVILEGED_ROLES

        return {
            "destroy": is_owner_or_admin,
            "update": is_owner_or_admin,
            "partial_update": is_owner_or_admin,
            "retrieve": is_owner_or_admin,
        }


class NotificationModeChoices(models.TextChoices):
    """How a collaborator is told about new responses."""

    OFF = "off", _("Off")
    EACH = "each", _("Each response")
    DAILY_DIGEST = "daily_digest", _("Daily digest")


class NotificationSubscription(BaseModel):
    """Whether (and how) a user is emailed when a form gets a response."""

    form = models.ForeignKey(
        Form, on_delete=models.CASCADE, related_name="notification_subscriptions"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notification_subscriptions"
    )
    mode = models.CharField(
        max_length=20, choices=NotificationModeChoices.choices, default=NotificationModeChoices.OFF
    )
    include_answers = models.BooleanField(
        _("include answers"),
        default=True,
        help_text=_("Include the answers in the email body."),
    )
    # End of the window covered by the last daily digest sent (None: no digest sent yet).
    last_digest_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "forms_notification_subscription"
        verbose_name = _("notification subscription")
        verbose_name_plural = _("notification subscriptions")
        constraints = [
            models.UniqueConstraint(
                fields=["form", "user"],
                name="unique_notification_subscription",
                violation_error_message=_("This user already has a subscription to this form."),
            ),
        ]

    def __str__(self):
        return f"{self.user!s} / {self.form!s}: {self.mode:s}"


class EmailDeliveryKindChoices(models.TextChoices):
    """The kinds of mail whose delivery is tracked."""

    RESPONSE_NOTIFICATION = "response_notification", _("Response notification")
    RESPONSE_SUMMARY = "response_summary", _("Responses summary")
    RESPONDENT_RECEIPT = "respondent_receipt", _("Respondent receipt")
    EXPORT_READY = "export_ready", _("Export ready")
    RESPONSE_DIGEST = "response_digest", _("Responses digest")


class EmailDeliveryStatusChoices(models.TextChoices):
    """Where a tracked mail stands."""

    PENDING = "pending", _("Pending")
    SENT = "sent", _("Sent")
    FAILED = "failed", _("Failed")


class EmailDelivery(BaseModel):
    """Audit and idempotency of an outgoing mail: a Celery retry never sends it twice."""

    kind = models.CharField(max_length=40, choices=EmailDeliveryKindChoices.choices)
    # Null for the mails of several forms (digests).
    form = models.ForeignKey(
        Form, on_delete=models.CASCADE, null=True, blank=True, related_name="email_deliveries"
    )
    # Null for the mails that are not about one response (summaries).
    response = models.ForeignKey(
        Response, on_delete=models.CASCADE, null=True, blank=True, related_name="email_deliveries"
    )
    # Set for the mails about an export.
    export = models.ForeignKey(
        "Export", on_delete=models.CASCADE, null=True, blank=True, related_name="email_deliveries"
    )
    # The local day of the user, for the digests: one per recipient and day.
    digest_date = models.DateField(null=True, blank=True)
    recipient = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20,
        choices=EmailDeliveryStatusChoices.choices,
        default=EmailDeliveryStatusChoices.PENDING,
    )
    error = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "forms_email_delivery"
        verbose_name = _("email delivery")
        verbose_name_plural = _("email deliveries")
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "response", "recipient"], name="unique_email_delivery"
            ),
            models.UniqueConstraint(
                fields=["kind", "export", "recipient"], name="unique_email_delivery_export"
            ),
            models.UniqueConstraint(
                fields=["kind", "digest_date", "recipient"], name="unique_email_delivery_digest"
            ),
        ]

    def __str__(self):
        return f"{self.kind:s} to {self.recipient:s}: {self.status:s}"

    def mark_sent(self):
        """Record that the mail left."""
        self.status = EmailDeliveryStatusChoices.SENT
        self.error = ""
        self.sent_at = timezone.now()
        self.save(update_fields=["status", "error", "sent_at", "updated_at"])

    def mark_failed(self, error):
        """Record the last error of an attempt."""
        self.status = EmailDeliveryStatusChoices.FAILED
        self.error = str(error)[:1000]
        self.save(update_fields=["status", "error", "updated_at"])


class ExportStatusChoices(models.TextChoices):
    """Where an asynchronous export stands."""

    PENDING = "pending", _("Pending")
    DONE = "done", _("Done")
    FAILED = "failed", _("Failed")


class Export(BaseModel):
    """A large export of the responses, prepared by a worker and kept until it expires."""

    form = models.ForeignKey(Form, on_delete=models.CASCADE, related_name="exports")
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="exports")
    format = models.CharField(max_length=10)
    status = models.CharField(
        max_length=20,
        choices=ExportStatusChoices.choices,
        default=ExportStatusChoices.PENDING,
    )
    # Key of the file in the default storage, empty until the export is done (or once deleted).
    file_key = models.CharField(max_length=255, blank=True)
    response_count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "forms_export"
        verbose_name = _("export")
        verbose_name_plural = _("exports")

    def __str__(self):
        return f"Export {self.format:s} of {self.form_id!s}: {self.status:s}"


class DriveConnectionStatusChoices(models.TextChoices):
    """Whether the stored Drive token of a user still works."""

    ACTIVE = "active", _("Active")
    REVOKED = "revoked", _("Revoked")
    ERROR = "error", _("Error")


class DriveConnection(BaseModel):
    """The offline token that lets Forms write to the Drive of a user (see doc 06 §3)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="drive_connection")
    refresh_token = EncryptedTextField(blank=True)
    access_token = EncryptedTextField(blank=True)
    access_token_expires_at = models.DateTimeField(null=True, blank=True)
    scopes = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=DriveConnectionStatusChoices.choices,
        default=DriveConnectionStatusChoices.ACTIVE,
    )
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "forms_drive_connection"
        verbose_name = _("Drive connection")
        verbose_name_plural = _("Drive connections")

    def __str__(self):
        return f"Drive connection of {self.user!s}: {self.status:s}"

    @property
    def is_active(self):
        """Whether syncs may use the connection."""
        return self.status == DriveConnectionStatusChoices.ACTIVE


class DriveFileFormatChoices(models.TextChoices):
    """Formats of the responses spreadsheet."""

    XLSX = "xlsx", _("Excel (.xlsx)")
    ODS = "ods", _("OpenDocument (.ods)")


class DriveLinkStatusChoices(models.TextChoices):
    """Where the responses spreadsheet of a form stands."""

    # Being created, or rewritten
    SYNCING = "syncing", _("Syncing")
    ACTIVE = "active", _("Active")
    # Last sync failed, it is retried
    ERROR = "error", _("Error")
    # Stopped after too many failures or a revoked connection: needs the owner
    PAUSED = "paused", _("Paused")
    # The file was deleted in Drive or access to it is lost: needs a new spreadsheet
    BROKEN = "broken", _("Broken")


class DriveSpreadsheetLink(BaseModel):
    """The spreadsheet in Drive that receives the responses of a form (one way, see doc 06)."""

    form = models.OneToOneField(Form, on_delete=models.CASCADE, related_name="drive_link")
    # Whose Drive connection writes the file: the user who created it.
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="drive_links")
    drive_item_id = models.CharField(max_length=255, blank=True)
    drive_parent_id = models.CharField(max_length=255, blank=True)
    file_format = models.CharField(
        max_length=10, choices=DriveFileFormatChoices.choices, default=DriveFileFormatChoices.XLSX
    )
    status = models.CharField(
        max_length=20,
        choices=DriveLinkStatusChoices.choices,
        default=DriveLinkStatusChoices.SYNCING,
    )
    # Set by every change to the responses or questions, cleared by the sync that includes it.
    dirty_since = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_synced_response_count = models.PositiveIntegerField(default=0)
    # A code of `core.drive.client.DriveError` (shown translated by the frontend).
    last_error = models.CharField(max_length=100, blank=True)
    consecutive_failures = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "forms_drive_spreadsheet_link"
        verbose_name = _("Drive spreadsheet link")
        verbose_name_plural = _("Drive spreadsheet links")

    def __str__(self):
        return f"Drive spreadsheet of {self.form!s}: {self.status:s}"

    @property
    def filename(self):
        """Name of the file in Drive."""
        title = " ".join(self.form.title.split())[:200] or "Form"
        return f"{title} ({_('responses')}).{self.file_format}"
