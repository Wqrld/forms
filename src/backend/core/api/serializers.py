"""Client serializers for the forms core app."""

from django.db import transaction
from django.utils.translation import gettext_lazy as _

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from pydantic import ValidationError as PydanticValidationError
from rest_framework import serializers

from core import exports, models
from core.questions import get_question_type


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
        ]
        read_only_fields = ["id", "position"]

    def update(self, instance, validated_data):
        """On a type change, keep the config options that the new type knows."""
        new_type = validated_data.get("type", instance.type)
        if new_type != instance.type:
            known = get_question_type(new_type).config_model.model_fields
            validated_data.setdefault(
                "config", {key: value for key, value in instance.config.items() if key in known}
            )
            validated_data.setdefault("validation", None)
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


class FormListSerializer(serializers.ModelSerializer):
    """Serialize forms for the lists: no questions nor settings."""

    is_favorite = serializers.BooleanField(read_only=True)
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
            if field not in ("title", "description", "settings", "response_reach")
        ]

    @transaction.atomic
    def create(self, validated_data):
        """Create the form for the current user, with an empty question to start from."""
        user = self.context["request"].user
        form = models.Form.objects.create(creator=user, **validated_data)
        models.FormAccess.objects.create(form=form, user=user, role=models.RoleChoices.OWNER)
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


class ResponseSerializer(serializers.ModelSerializer):
    """Serialize a response as a row of the responses table."""

    class Meta:
        model = models.Response
        fields = ["id", "number", "submitted_at", "respondent_email", "answers"]
        read_only_fields = fields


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
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(has_nul(key) or has_nul(item) for key, item in value.items())
    if isinstance(value, list):
        return any(has_nul(item) for item in value)
    return False


# pylint: disable=abstract-method
class ResponseSubmitSerializer(serializers.Serializer):
    """A submission of a respondent. `website` is the honeypot: humans leave it empty."""

    version = serializers.IntegerField(min_value=1)
    answers = serializers.DictField()
    respondent_email = serializers.EmailField(required=False)
    website = serializers.CharField(required=False, allow_blank=True)

    def validate_answers(self, answers):
        """The database cannot store the NUL character."""
        if has_nul(answers):
            raise serializers.ValidationError(_("Invalid character."), code="invalid_character")
        return answers
