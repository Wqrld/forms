"""Client serializers for the forms core app."""

from django.conf import settings
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from pydantic import ValidationError as PydanticValidationError
from rest_framework import serializers

from core import exports, models
from core.drive.client import get_open_url
from core.keys import KEY_MAX_LENGTH, KEY_RE
from core.questions import get_question_type

MAX_QUESTION_TITLE_LENGTH = 1000
MAX_QUESTION_DESCRIPTION_LENGTH = 5000


class UserSerializer(serializers.ModelSerializer):
    """Serialize users."""

    last_release_note_seen = serializers.RegexField(
        r"^[0-9]+\.[0-9]+\.[0-9]+$",
        max_length=85,
        required=False,
        allow_null=True,
        allow_blank=False,
    )

    class Meta:
        model = models.User
        fields = [
            "id",
            "email",
            "full_name",
            "short_name",
            "language",
            "last_release_note_seen",
        ]
        read_only_fields = ["id", "email", "full_name", "short_name"]


@extend_schema_field(OpenApiTypes.OBJECT)
class FormSettingsField(serializers.Field):
    """The settings of a form: a partial update is merged into the current settings."""

    def to_representation(self, value):
        return value.model_dump(mode="json")

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")
        current = self.parent.instance.settings if self.parent.instance else models.FormSettings()
        try:
            return models.FormSettings.model_validate({**current.model_dump(), **data})
        except PydanticValidationError as err:
            raise serializers.ValidationError(
                {".".join(map(str, error["loc"])): [error["msg"]] for error in err.errors()}
            ) from err


class QuestionSerializer(serializers.ModelSerializer):
    """Serialize the questions of the draft. Config and validation are checked by the model."""

    # Generated from the title if not given; unique in the form.
    key = serializers.CharField(max_length=KEY_MAX_LENGTH, required=False)
    title = serializers.CharField(
        max_length=MAX_QUESTION_TITLE_LENGTH, required=False, allow_blank=True
    )
    description = serializers.CharField(
        max_length=MAX_QUESTION_DESCRIPTION_LENGTH, required=False, allow_blank=True
    )

    class Meta:
        model = models.Question
        fields = [
            "id",
            "position",
            "type",
            "title",
            "description",
            "required",
            "config",
            "validation",
            "key",
        ]
        read_only_fields = ["id", "position"]

    def validate_key(self, key):
        """A slug that no other question of the form has."""
        if not KEY_RE.match(key):
            raise serializers.ValidationError(
                _("Use lowercase letters, digits, _ and -."), code="invalid_key"
            )
        form = self.context["view"].form
        others = models.Question.objects.filter(form=form, key=key)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError(
                _("This key is already used in this form."), code="key_taken"
            )
        return key

    def update(self, instance, validated_data):
        """On a type change, keep the config options that the new type knows."""
        new_type = validated_data.get("type", instance.type)
        if new_type != instance.type:
            known = get_question_type(new_type).config_model.model_fields
            validated_data.setdefault(
                "config", {key: value for key, value in instance.config.items() if key in known}
            )
            validated_data.setdefault("validation", None)
        if "key" not in validated_data and "title" in validated_data:
            if new_key := instance.key_for_new_title(validated_data["title"]):
                validated_data["key"] = new_key
        return super().update(instance, validated_data)


class QuestionCreateSerializer(QuestionSerializer):
    """Create a question, optionally at a given position."""

    position = serializers.IntegerField(min_value=0, required=False)

    class Meta(QuestionSerializer.Meta):
        read_only_fields = ["id"]


# pylint: disable=abstract-method
class QuestionReorderSerializer(serializers.Serializer):
    """The new order of the questions of a form."""

    order = serializers.ListField(child=serializers.UUIDField())


class AcceptingSerializer(serializers.Serializer):
    """Open or close a form to new responses."""

    accepting_responses = serializers.BooleanField()


# Live settings: they apply at once and touch neither the draft nor its revision.
LIVE_FORM_FIELDS = frozenset({"opens_at", "closes_at", "max_responses"})


class FormListSerializer(serializers.ModelSerializer):
    """Serialize forms for the lists: no questions nor settings."""

    is_favorite = serializers.BooleanField(read_only=True)
    response_state = serializers.CharField(read_only=True)
    user_role = serializers.SerializerMethodField(read_only=True)
    abilities = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Form
        fields = [
            "id",
            "title",
            "description",
            "status",
            "accepting_responses",
            "response_state",
            "opens_at",
            "closes_at",
            "max_responses",
            "is_blocked",
            "has_unpublished_changes",
            "response_count",
            "last_response_at",
            "created_at",
            "updated_at",
            "deleted_at",
            "is_favorite",
            "user_role",
            "abilities",
        ]
        read_only_fields = fields

    def get_user_role(self, form) -> str | None:
        """Return the role of the current user on the form."""
        return form.get_role(self.context["request"].user)

    def get_abilities(self, form) -> dict:
        """Return the abilities of the current user on the form."""
        return form.get_abilities(self.context["request"].user)


class FormSerializer(FormListSerializer):
    """Serialize a form with its draft questions, for retrieval and edition."""

    settings = FormSettingsField(required=False)
    questions = QuestionSerializer(many=True, read_only=True)
    current_version = serializers.IntegerField(
        source="current_version.number", read_only=True, allow_null=True
    )

    class Meta(FormListSerializer.Meta):
        fields = [
            *FormListSerializer.Meta.fields,
            "slug",
            "settings",
            "response_reach",
            "link_reach",
            "link_role",
            "draft_revision",
            "current_version",
            "questions",
        ]
        read_only_fields = [
            field
            for field in fields
            if field
            not in ("title", "description", "settings", "response_reach", *LIVE_FORM_FIELDS)
        ]

    def validate(self, attrs):
        """The form closes after it opens, and its cap is within the operator's."""
        opens_at = attrs.get("opens_at", getattr(self.instance, "opens_at", None))
        closes_at = attrs.get("closes_at", getattr(self.instance, "closes_at", None))
        if opens_at and closes_at and closes_at <= opens_at:
            raise serializers.ValidationError(
                {"closes_at": _("The closing date must be after the opening date.")},
                code="closes_before_opens",
            )
        cap = settings.FORMS_MAX_RESPONSES_PER_FORM
        if attrs.get("max_responses") and cap is not None and attrs["max_responses"] > cap:
            raise serializers.ValidationError(
                {"max_responses": _("The limit cannot exceed %(max)s responses.") % {"max": cap}},
                code="max_responses_too_high",
            )
        return attrs

    def validate_response_reach(self, reach):
        """Public responses can be forbidden by the operator."""
        if reach == models.LinkReachChoices.PUBLIC and not settings.FORMS_ALLOW_PUBLIC_RESPONSES:
            raise serializers.ValidationError(
                _("Forms open to anybody are disabled on this instance."),
                code="public_responses_disabled",
            )
        return reach

    @transaction.atomic
    def create(self, validated_data):
        """Create the form for the current user, with an empty question to start from."""
        if not settings.FORMS_ALLOW_PUBLIC_RESPONSES:
            validated_data.setdefault("response_reach", models.LinkReachChoices.AUTHENTICATED)
        user = self.context["request"].user
        form = models.Form.objects.create(creator=user, **validated_data)
        models.FormAccess.objects.create(form=form, user=user, role=models.RoleChoices.OWNER)
        models.NotificationSubscription.objects.create(form=form, user=user, mode="each")
        models.Question.objects.create(form=form, type="short_text")
        return form

    def update(self, instance, validated_data):
        """
        Save only the updated fields, so that the concurrent changes of other fields (the
        draft revision) are not overwritten. Title, description and settings are the draft.
        """
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save(update_fields=[*validated_data, "updated_at"])
        if validated_data.keys() & {"title", "description", "settings"}:
            instance.mark_draft_changed()
        return instance


class FormLinkSerializer(serializers.ModelSerializer):
    """
    Serialize the edit link configuration (who the collaborator link lets in, and as what).
    This is not who can respond to the form (`response_reach`).
    """

    link_reach = serializers.ChoiceField(choices=models.LinkReachChoices.choices, required=True)
    link_role = serializers.ChoiceField(
        choices=models.LinkRoleChoices.choices, required=False, allow_null=True
    )

    class Meta:
        model = models.Form
        fields = ["link_reach", "link_role"]

    def validate(self, attrs):
        """Check that the reach and role are a combination offered by `link_select_options`."""
        link_reach = attrs["link_reach"]
        link_role = attrs.get("link_role")
        options = models.LinkReachChoices.get_select_options(
            models.LinkReachChoices.RESTRICTED, None
        )
        if link_reach not in options:
            raise serializers.ValidationError(
                {"link_reach": _("Link reach '%(reach)s' is not allowed.") % {"reach": link_reach}}
            )
        allowed_roles = options[link_reach]
        if not allowed_roles:
            # Restricted: no link role (the stored one is kept, and ignored).
            if link_role is not None:
                raise serializers.ValidationError(
                    {"link_role": _("The link role must be empty when the link is restricted.")}
                )
            attrs.pop("link_role", None)
        elif link_role not in allowed_roles:
            raise serializers.ValidationError(
                {"link_role": _("Link role '%(role)s' is not allowed.") % {"role": link_role}}
            )
        return attrs


class ResponseSerializer(serializers.ModelSerializer):
    """Serialize a response as a row of the responses table."""

    class Meta:
        model = models.Response
        fields = ["id", "number", "submitted_at", "respondent_email", "answers", "hidden_values"]
        read_only_fields = fields


class QuestionTextSerializer(serializers.Serializer):
    """A text answer of a question, with the response it belongs to."""

    id = serializers.UUIDField(read_only=True)
    number = serializers.IntegerField(read_only=True)
    submitted_at = serializers.DateTimeField(read_only=True)
    text = serializers.CharField(read_only=True)


class ResponseDetailSerializer(ResponseSerializer):
    """Serialize a response with the version of the form that it answered."""

    version = serializers.IntegerField(source="form_version.number", read_only=True)
    schema = serializers.JSONField(source="form_version.schema", read_only=True)

    class Meta(ResponseSerializer.Meta):
        fields = [*ResponseSerializer.Meta.fields, "version", "schema"]
        read_only_fields = fields


# pylint: disable=abstract-method
class ExportSerializer(serializers.Serializer):
    """The format of an export of the responses."""

    format = serializers.ChoiceField(choices=list(exports.FORMATS))


def has_nul(value):
    """Whether a JSON value holds the NUL character, in a string, key or nested value."""
    pending = [value]  # iterative: a deeply nested value must not exhaust the stack
    while pending:
        current = pending.pop()
        if isinstance(current, str):
            if "\x00" in current:
                return True
        elif isinstance(current, dict):
            pending.extend(current.keys())
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)
    return False


# pylint: disable=abstract-method
class ResponseSubmitSerializer(serializers.Serializer):
    """A submission of a respondent. `hp_trap` is the honeypot: humans leave it empty."""

    version = serializers.IntegerField(min_value=1)
    answers = serializers.DictField()
    respondent_email = serializers.EmailField(required=False)
    # `?h.<key>=…` values; the ones that the form does not declare are dropped by the view.
    hidden = serializers.DictField(
        child=serializers.CharField(allow_blank=True, trim_whitespace=False), required=False
    )
    # The respondent ticked "send me a copy" (`send_respondent_copy` = `opt_in`).
    send_copy = serializers.BooleanField(required=False, default=False)
    hp_trap = serializers.CharField(required=False, allow_blank=True)

    def validate_answers(self, answers):
        """No more keys than a form has questions; the database cannot store the NUL character."""
        if len(answers) > settings.FORMS_MAX_QUESTIONS:
            raise serializers.ValidationError(_("Too many answers."), code="too_many_answers")
        if has_nul(answers):
            raise serializers.ValidationError(_("Invalid character."), code="invalid_character")
        return answers

    def validate_hidden(self, hidden):
        """The database cannot store the NUL character."""
        if has_nul(hidden):
            raise serializers.ValidationError(_("Invalid character."), code="invalid_character")
        return hidden


class UserSearchSerializer(serializers.ModelSerializer):
    """Serialize the users found by a search: what is needed to pick one, nothing more."""

    class Meta:
        model = models.User
        fields = ["id", "email", "full_name", "short_name"]
        read_only_fields = fields


class UserLightSerializer(UserSearchSerializer):
    """Serialize users without their email, for the readers of a form."""

    class Meta(UserSearchSerializer.Meta):
        fields = ["id", "full_name", "short_name"]
        read_only_fields = fields


class FormAccessSerializer(serializers.ModelSerializer):
    """Serialize form accesses."""

    user_id = serializers.PrimaryKeyRelatedField(
        queryset=models.User.objects.filter(is_active=True),
        write_only=True,
        source="user",
        required=False,
        allow_null=True,
    )
    user = UserSearchSerializer(read_only=True)
    team = serializers.CharField(required=False, allow_blank=True, max_length=100)
    abilities = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.FormAccess
        fields = ["id", "user", "user_id", "team", "role", "abilities"]
        read_only_fields = ["id", "abilities"]

    def get_abilities(self, instance) -> dict:
        """Return abilities of the logged-in user on the instance."""
        request = self.context.get("request")
        return instance.get_abilities(request.user) if request else {}

    def validate(self, attrs):
        """On creation, exactly one of user and team, not already having an access."""
        if self.instance is not None:
            return attrs

        user, team = attrs.get("user"), attrs.get("team", "")
        if bool(user) == bool(team):
            raise serializers.ValidationError(
                _("Either user or team must be set, not both."), code="access_user_or_team"
            )
        existing = models.FormAccess.objects.filter(form_id=self.context["form_id"])
        if (user and existing.filter(user=user).exists()) or (
            team and existing.filter(team=team).exists()
        ):
            raise serializers.ValidationError(
                _("This user or team already has an access to this form."),
                code="access_already_exists",
            )
        return attrs

    def update(self, instance, validated_data):
        """Only the role can change: the targeted user or team is fixed."""
        validated_data.pop("user", None)
        validated_data.pop("team", None)
        return super().update(instance, validated_data)


class FormAccessLightSerializer(FormAccessSerializer):
    """Serialize form accesses for the users who cannot manage them: no email."""

    user = UserLightSerializer(read_only=True)

    class Meta(FormAccessSerializer.Meta):
        read_only_fields = ["id", "user", "team", "role", "abilities"]


class InvitationSerializer(serializers.ModelSerializer):
    """Serialize invitations."""

    abilities = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Invitation
        fields = ["id", "abilities", "created_at", "email", "form", "role", "issuer", "is_expired"]
        read_only_fields = ["id", "abilities", "created_at", "form", "issuer", "is_expired"]

    def get_abilities(self, invitation) -> dict:
        """Return abilities of the logged-in user on the instance."""
        request = self.context.get("request")
        return invitation.get_abilities(request.user) if request else {}

    def validate(self, attrs):
        """On creation, the email must be new for this form and not belong to a known user."""
        if self.instance is not None:
            attrs.pop("email", None)  # the address of an invitation cannot change
            return attrs

        attrs["email"] = attrs["email"].lower()
        attrs["form_id"] = self.context["form_id"]
        attrs["issuer"] = self.context["request"].user
        if models.Invitation.objects.filter(
            form_id=attrs["form_id"], email__iexact=attrs["email"]
        ).exists():
            raise serializers.ValidationError(
                {"email": _("This email is already invited to this form.")},
                code="invitation_already_exists",
            )
        models.Invitation(email=attrs["email"], form_id=attrs["form_id"]).clean()
        return attrs


class NotificationSubscriptionSerializer(serializers.ModelSerializer):
    """The subscription of the current user to the responses of a form."""

    class Meta:
        model = models.NotificationSubscription
        fields = ["mode", "include_answers"]


class DriveConnectionSerializer(serializers.Serializer):
    """Whether the current user connected Drive (`GET /drive/connection/`)."""

    connected = serializers.BooleanField(read_only=True)
    status = serializers.CharField(read_only=True, allow_null=True)
    drive_app_url = serializers.CharField(read_only=True, allow_null=True)


class DriveSpreadsheetLinkSerializer(serializers.ModelSerializer):
    """The responses spreadsheet of a form and where its sync stands."""

    owner = UserLightSerializer(read_only=True)
    is_owner = serializers.SerializerMethodField()
    open_url = serializers.SerializerMethodField()

    class Meta:
        model = models.DriveSpreadsheetLink
        fields = [
            "status",
            "file_format",
            "drive_item_id",
            "open_url",
            "owner",
            "is_owner",
            "dirty_since",
            "last_synced_at",
            "last_synced_response_count",
            "last_error",
            "created_at",
        ]
        read_only_fields = fields

    def get_is_owner(self, link):
        """Whether the current user's connection writes the file."""
        return link.owner_id == self.context["request"].user.pk

    def get_open_url(self, link):
        """Where the file opens: in Drive, or the API itself in fake mode (no Drive to open)."""
        if not link.drive_item_id:
            return None
        if settings.DRIVE_AUTH_MODE == "fake":
            return self.context["request"].build_absolute_uri(
                f"/api/{settings.API_VERSION}/forms/{link.form_id}/drive-spreadsheet/file/"
            )
        return get_open_url(link.drive_item_id)


class DriveSpreadsheetCreateSerializer(serializers.Serializer):
    """`POST /forms/{id}/drive-spreadsheet/`: format, and folder (default: the Forms folder)."""

    file_format = serializers.ChoiceField(
        choices=models.DriveFileFormatChoices.choices, default=models.DriveFileFormatChoices.XLSX
    )
    parent_id = serializers.CharField(max_length=255, required=False, allow_blank=True)
