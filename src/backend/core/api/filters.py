"""API filters for the forms core application."""

from datetime import timedelta

from django.db.models import Q, TextChoices, TextField
from django.db.models.functions import Cast
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

import django_filters

from core import models

# A form is "recent" if it was modified in the last days.
RECENT_DAYS = 30


class ScopeChoices(TextChoices):
    """Choices for the scope filter of the list of forms."""

    MINE = "mine", _("Mine")
    SHARED = "shared", _("Shared with me")
    RECENT = "recent", _("Recent")
    FAVORITES = "favorites", _("Favorites")


class FormFilter(django_filters.FilterSet):
    """
    Filter the forms of the list. The queryset must be annotated with `user_roles` and
    `is_favorite`.
    """

    title = django_filters.CharFilter(
        field_name="title", lookup_expr="unaccent__icontains", label=_("Title")
    )
    scope = django_filters.ChoiceFilter(
        choices=ScopeChoices.choices, method="filter_scope", label=_("Scope")
    )
    ordering = django_filters.OrderingFilter(
        fields=["created_at", "updated_at", "title", "is_favorite"]
    )

    class Meta:
        model = models.Form
        fields = ["title", "scope"]

    # pylint: disable=unused-argument
    def filter_scope(self, queryset, name, value):
        """Restrict the forms to a scope."""
        owner = [models.RoleChoices.OWNER]
        if value == ScopeChoices.MINE:
            return queryset.filter(user_roles__contains=owner)
        if value == ScopeChoices.SHARED:
            return queryset.exclude(user_roles__contains=owner)
        if value == ScopeChoices.FAVORITES:
            return queryset.filter(is_favorite=True)
        return queryset.filter(updated_at__gte=timezone.now() - timedelta(days=RECENT_DAYS))


class ResponseFilter(django_filters.FilterSet):
    """Filter and order the responses of a form."""

    submitted_after = django_filters.IsoDateTimeFilter(field_name="submitted_at", lookup_expr="gte")
    q = django_filters.CharFilter(method="filter_q", label=_("Search"))
    ordering = django_filters.OrderingFilter(
        fields=(("submitted_at", "submitted_at"), ("number", "number"))
    )

    class Meta:
        model = models.Response
        fields = []

    def filter_q(self, queryset, name, value):  # pylint: disable=unused-argument
        """Search the email of the respondent and the text of the answers."""
        return queryset.annotate(answers_text=Cast("answers", TextField())).filter(
            Q(respondent_email__icontains=value) | Q(answers_text__icontains=value)
        )
