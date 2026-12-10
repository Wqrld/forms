"""
Core application factories
"""

from django.conf import settings
from django.contrib.auth.hashers import make_password

import factory.fuzzy

from core import models


class UserFactory(factory.django.DjangoModelFactory):
    """A factory to random users for testing purposes."""

    class Meta:
        model = models.User
        skip_postgeneration_save = True

    sub = factory.Sequence(lambda n: f"user{n!s}")
    email = factory.Faker("email")
    full_name = factory.Faker("name")
    short_name = factory.Faker("first_name")
    language = factory.fuzzy.FuzzyChoice([lang[0] for lang in settings.LANGUAGES])
    password = make_password("password")


class FormFactory(factory.django.DjangoModelFactory):
    """A factory to create forms (drafts by default) for testing purposes."""

    class Meta:
        model = models.Form
        skip_postgeneration_save = True

    title = factory.Faker("sentence", nb_words=3)
    description = factory.Faker("paragraph")
    creator = factory.SubFactory(UserFactory)

    @factory.post_generation
    def users(self, create, extracted, **kwargs):
        """Add accesses to the form from a list of (user, role) tuples or just users."""
        if create and extracted:
            for item in extracted:
                if isinstance(item, models.User):
                    FormAccessFactory(form=self, user=item)
                else:
                    FormAccessFactory(form=self, user=item[0], role=item[1])


class QuestionFactory(factory.django.DjangoModelFactory):
    """A factory to create short text questions for testing purposes."""

    class Meta:
        model = models.Question

    form = factory.SubFactory(FormFactory)
    position = factory.Sequence(lambda n: n)
    type = "short_text"
    title = factory.Faker("sentence", nb_words=4)
    description = ""
    required = False
    config = factory.Dict({})


class SingleChoiceQuestionFactory(QuestionFactory):
    """A single choice question with two options."""

    type = "single_choice"
    config = factory.LazyFunction(
        lambda: {
            "options": [{"id": "o1", "label": "Yes"}, {"id": "o2", "label": "No"}],
            "allow_other": False,
        }
    )


class FormVersionFactory(factory.django.DjangoModelFactory):
    """A factory to create form versions for testing purposes."""

    class Meta:
        model = models.FormVersion

    form = factory.SubFactory(FormFactory)
    number = factory.Sequence(lambda n: n + 1)
    schema = factory.LazyAttribute(lambda o: o.form.build_schema())
    published_by = factory.SelfAttribute("form.creator")


class ResponseFactory(factory.django.DjangoModelFactory):
    """A factory to create responses for testing purposes."""

    class Meta:
        model = models.Response

    form = factory.SubFactory(FormFactory)
    form_version = factory.SubFactory(FormVersionFactory, form=factory.SelfAttribute("..form"))
    number = factory.Sequence(lambda n: n + 1)
    answers = factory.Dict({})


class FormAccessFactory(factory.django.DjangoModelFactory):
    """A factory to create form accesses for a user (or a team with `user=None, team=...`)."""

    class Meta:
        model = models.FormAccess

    form = factory.SubFactory(FormFactory)
    user = factory.SubFactory(UserFactory)
    role = factory.fuzzy.FuzzyChoice([r[0] for r in models.RoleChoices.choices])


class InvitationFactory(factory.django.DjangoModelFactory):
    """A factory to create invitations to a form."""

    class Meta:
        model = models.Invitation

    email = factory.Faker("email")
    form = factory.SubFactory(FormFactory)
    role = factory.fuzzy.FuzzyChoice([r[0] for r in models.RoleChoices.choices])
    issuer = factory.SubFactory(UserFactory)


class LinkTraceFactory(factory.django.DjangoModelFactory):
    """A factory to create link traces."""

    class Meta:
        model = models.LinkTrace

    form = factory.SubFactory(FormFactory)
    user = factory.SubFactory(UserFactory)


class FormFavoriteFactory(factory.django.DjangoModelFactory):
    """A factory to create form favorites."""

    class Meta:
        model = models.FormFavorite

    form = factory.SubFactory(FormFactory)
    user = factory.SubFactory(UserFactory)


class NotificationSubscriptionFactory(factory.django.DjangoModelFactory):
    """A factory to create notification subscriptions (one email per response by default)."""

    class Meta:
        model = models.NotificationSubscription

    form = factory.SubFactory(FormFactory)
    user = factory.SubFactory(UserFactory)
    mode = "each"


class EmailDeliveryFactory(factory.django.DjangoModelFactory):
    """A factory to create tracked email deliveries."""

    class Meta:
        model = models.EmailDelivery

    kind = "response_notification"
    form = factory.SubFactory(FormFactory)
    response = factory.SubFactory(ResponseFactory, form=factory.SelfAttribute("..form"))
    recipient = factory.Faker("email")


class DriveConnectionFactory(factory.django.DjangoModelFactory):
    """A factory to create Drive connections."""

    class Meta:
        model = models.DriveConnection

    user = factory.SubFactory(UserFactory)
    refresh_token = factory.Faker("pystr", min_chars=40, max_chars=40)
    status = "active"


class DriveSpreadsheetLinkFactory(factory.django.DjangoModelFactory):
    """A factory to create responses spreadsheet links (the owner is connected to Drive)."""

    class Meta:
        model = models.DriveSpreadsheetLink
        skip_postgeneration_save = True

    form = factory.SubFactory(FormFactory)
    owner = factory.SubFactory(UserFactory)
    drive_item_id = factory.Faker("uuid4")
    drive_parent_id = factory.Faker("uuid4")
    status = "active"

    @factory.post_generation
    def connected(self, create, extracted, **kwargs):
        """Give the owner an active connection, unless `connected=False`."""
        if create and extracted is not False:
            DriveConnectionFactory(user=self.owner)
