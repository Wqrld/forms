# ruff: noqa: S106
"""create_demo management command"""

import random
import time
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from lasuite.drf.models.choices import RoleChoices

from core import factories, models
from core.questions import clean_answers, get_question_type

from demo import defaults

# Roles given to the collaborators of a form, in turn
COLLABORATOR_ROLES = [
    RoleChoices.ADMIN,
    RoleChoices.EDITOR,
    RoleChoices.READER,
    RoleChoices.EDITOR,
    RoleChoices.OWNER,
]
INVITATION_ROLES = [RoleChoices.READER, RoleChoices.EDITOR, RoleChoices.ADMIN]
# Probability that an optional question is left unanswered
SKIP_PROBABILITY = {"long_text": 0.45, "date": 0.3}
DEFAULT_SKIP_PROBABILITY = 0.2


class Timeit:
    """A utility context manager to time execution."""

    def __init__(self, stdout, sentence):
        """Set the sentence to be displayed for timing information."""
        self.sentence = sentence
        self.start = None
        self.stdout = stdout

    def __enter__(self):
        """Start timer upon entering context manager."""
        self.start = time.perf_counter()
        self.stdout.write(self.sentence, ending=".")

    def __exit__(self, exc_type, exc_value, exc_tb):
        """Display elapsed time upon leaving context manager."""
        if exc_type is None:
            self.stdout.write(f" Took {time.perf_counter() - self.start:g} seconds")


def create_user(email, language=None):
    """Create a regular user identified by its email"""
    return factories.UserFactory(
        admin_email=email,
        email=email,
        sub=email,
        password="!",
        is_superuser=False,
        is_active=True,
        is_staff=False,
        **({"language": language} if language else {}),
    )


def new_uuid(rng):
    """A random UUID drawn from the seeded generator, so that ids are stable between runs."""
    return uuid.UUID(int=rng.getrandbits(128), version=4)


def pick(rng, items, weights=None):
    """Pick one item with a decreasing skew by default, or with the given relative weights."""
    items = list(items)
    if weights is None or len(weights) != len(items):
        weights = [1 / (index + 1) for index in range(len(items))]
    return rng.choices(items, weights=weights)[0]


def _other(rng, config, spec):
    """An "Other" free text when the question allows it, drawn from the samples."""
    samples = spec.get("samples", [])
    if config.get("allow_other") and samples and rng.random() < spec.get("other", 0.05):
        return rng.choice(samples)
    return None


def _single_choice(rng, question, spec, _now):
    config = question["config"]
    if other := _other(rng, config, spec):
        return {"other": other}
    return {"option": pick(rng, [o["id"] for o in config["options"]], spec.get("weights"))}


def _multiple_choice(rng, question, spec, _now):
    config = question["config"]
    ids = [o["id"] for o in config["options"]]
    weights = spec.get("weights") or [1 / (index + 1) for index in range(len(ids))]
    top = max(weights)
    selected = [i for i, w in zip(ids, weights, strict=True) if rng.random() < 0.75 * w / top]
    answer = {"options": selected or [pick(rng, ids, weights)]}
    if other := _other(rng, config, spec):
        answer["other"] = other
    return answer


def _linear_scale(rng, question, spec, _now):
    config = question["config"]
    return pick(rng, range(config["min"], config["max"] + 1), spec.get("weights"))


def _date(rng, _question, spec, now):
    low, high = spec.get("date_offset", [-30, 0])
    return (now + timedelta(days=rng.randint(low, high))).date().isoformat()


def _number(rng, question, _spec, _now):
    config = question["config"]
    return rng.randint(int(config.get("min") or 0), int(config.get("max") or 10))


def _rating(rng, question, spec, _now):
    return pick(rng, range(1, question["config"].get("max", 5) + 1), spec.get("weights"))


def _time(rng, _question, _spec, _now):
    return f"{rng.randint(8, 20):02d}:{rng.choice(['00', '15', '30', '45'])}"


def _text(rng, _question, spec, _now):
    return rng.choice(spec["samples"]) if spec.get("samples") else None


ANSWER_GENERATORS = {
    "single_choice": _single_choice,
    "dropdown": _single_choice,
    "multiple_choice": _multiple_choice,
    "linear_scale": _linear_scale,
    "date": _date,
    "short_text": _text,
    "long_text": _text,
    "email": _text,
    "number": _number,
    "rating": _rating,
    "time": _time,
}


def generate_answer(rng, question, spec, now):
    """Draw a plausible raw answer for a serialised question, or None to leave it blank."""
    kind = question["type"]
    if not question["required"] and rng.random() < SKIP_PROBABILITY.get(
        kind, DEFAULT_SKIP_PROBABILITY
    ):
        return None
    return ANSWER_GENERATORS[kind](rng, question, spec, now)


def create_questions(rng, form, blueprint):
    """Create the draft questions of a form and return the generation hints by question id."""
    questions, specs = [], {}
    for position, spec in enumerate(blueprint["questions"]):
        question_type = get_question_type(spec["type"])
        question = models.Question(
            id=new_uuid(rng),
            form=form,
            position=position,
            type=spec["type"],
            title=spec["title"],
            description=spec.get("description", ""),
            required=spec.get("required", False),
            config=question_type.clean_config(spec.get("config")),
            validation=question_type.clean_validation(spec.get("validation")),
        )
        question.full_clean()
        questions.append(question)
        specs[str(question.id)] = spec
    models.Question.objects.bulk_create(questions)
    return specs


def build_response(rng, context, number, submitted_at):
    """Build one response with valid answers drawn from the generation hints."""
    form, version, specs, respondents = context
    questions = version.schema["questions"]
    collect_email = version.schema["settings"]["collect_email"]
    raw = {
        question["id"]: generate_answer(rng, question, specs[question["id"]], submitted_at)
        for question in questions
        if question["type"] != "text_block"
    }
    respondent = rng.choice(respondents) if collect_email == "verified" else None
    email = respondent.email if respondent else None
    if collect_email == "input":
        email = f"respondent{number:d}.{form.slug}@example.org".lower()
    return models.Response(
        id=new_uuid(rng),
        form=form,
        form_version=version,
        respondent=respondent,
        respondent_email=email,
        email_verified=collect_email == "verified",
        answers=clean_answers(questions, raw),
        submitted_at=submitted_at,
        number=number,
    )


def create_responses(rng, context, bounds, weight):
    """Create the responses of a published form, spread over the `bounds` period."""
    start, end = bounds
    span = (end - start).total_seconds()
    now = timezone.now()
    count = max(1, round(defaults.NB_OBJECTS["responses_per_form"] * weight))

    # More responses at the beginning of the period, during working hours.
    moments = sorted(start + timedelta(seconds=span * rng.random() ** 1.4) for _ in range(count))
    responses = [
        build_response(
            rng,
            context,
            number,
            min(moment.replace(hour=rng.randint(8, 18), minute=rng.randint(0, 59)), now),
        )
        for number, moment in enumerate(moments, start=1)
    ]
    models.Response.objects.bulk_create(responses)
    models.Form.objects.filter(pk=context[0].pk).update(
        response_count=len(responses),
        last_response_at=max(response.submitted_at for response in responses),
    )
    return len(responses)


def create_form(rng, blueprint, owner, index, users):
    """Create one form from a blueprint, publish it, add its responses. Return its counts."""
    now = timezone.now()
    status = blueprint["status"]
    created_at = now - timedelta(days=min(blueprint["age"], defaults.NB_OBJECTS["history_days"]))
    form = models.Form.objects.create(
        id=new_uuid(rng),
        title=blueprint["title"],
        description=blueprint["description"],
        creator=owner,
        slug=f"d{index:d}-{blueprint['key']}",
        response_reach=blueprint["response_reach"],
        settings=models.FormSettings(**blueprint["settings"]),
    )
    models.Form.objects.filter(pk=form.pk).update(created_at=created_at, updated_at=created_at)
    form.refresh_from_db()

    specs = create_questions(rng, form, blueprint)
    nb_responses = 0
    if status != "draft":
        version = form.publish(owner)
        published_at = created_at + timedelta(hours=2)
        models.FormVersion.objects.filter(pk=version.pk).update(
            published_at=published_at, created_at=published_at
        )
        version.refresh_from_db()
        end = now
        if status == "closed":
            end = now - timedelta(days=blueprint.get("closed_days_ago", 5))
            models.Form.objects.filter(pk=form.pk).update(
                status=models.FormStatusChoices.CLOSED, accepting_responses=False
            )
        elif status == "trashed":
            end = now - timedelta(days=2)
            models.Form.objects.filter(pk=form.pk).update(deleted_at=end)
        context = (form, version, specs, [owner, *users])
        nb_responses = create_responses(rng, context, (published_at, end), blueprint["weight"])
    return form, nb_responses


def create_accesses(rng, forms_by_owner, users):
    """Give the demo users varied roles on each other's forms, plus pending invitations."""
    accesses, invitations = [], []
    emails = defaults.INVITATION_EMAILS
    for owner, forms in forms_by_owner.items():
        others = [user for user in users if user != owner]
        for rank, form in enumerate(forms):
            accesses.append(models.FormAccess(form=form, user=owner, role=RoleChoices.OWNER))
            # The first user (the dev user) is always a collaborator on the forms of the others.
            start = 0 if owner != users[0] else rng.randrange(len(others))
            for offset in range(min(defaults.NB_OBJECTS["accesses_per_form"], len(others))):
                accesses.append(
                    models.FormAccess(
                        form=form,
                        user=others[(start + offset) % len(others)],
                        role=COLLABORATOR_ROLES[(rank + offset) % len(COLLABORATOR_ROLES)],
                    )
                )
            for offset in range(defaults.NB_OBJECTS["invitations_per_form"]):
                invitations.append(
                    models.Invitation(
                        form=form,
                        issuer=owner,
                        email=emails[(rank + offset) % len(emails)],
                        role=INVITATION_ROLES[(rank + offset) % len(INVITATION_ROLES)],
                    )
                )
    models.FormAccess.objects.bulk_create(accesses)
    models.Invitation.objects.bulk_create(invitations)
    return len(accesses), len(invitations)


def create_forms(stdout, users):
    """Create the demo forms, their versions, responses, accesses and invitations."""
    rng = random.Random(defaults.RANDOM_SEED)  # noqa: S311
    owners = users[: defaults.NB_OBJECTS["form_owners"]]
    forms_by_owner, nb_responses = {}, 0
    with Timeit(stdout, "Creating forms and responses"):
        with transaction.atomic():
            for index, owner in enumerate(owners):
                forms_by_owner[owner] = []
                for blueprint in defaults.FORMS:
                    form, count = create_form(rng, blueprint, owner, index, users)
                    forms_by_owner[owner].append(form)
                    nb_responses += count
    with Timeit(stdout, "Creating form accesses and invitations"):
        create_accesses(rng, forms_by_owner, users)
    stdout.write(
        f"Created {sum(len(f) for f in forms_by_owner.values()):d} forms "
        f"with {nb_responses:d} responses"
    )


def create_demo(stdout):
    """
    Create a database with demo data for developers to work in a realistic environment.
    """
    users = []
    with Timeit(stdout, "Creating users"):
        for user_id in range(defaults.NB_OBJECTS["users"]):
            users.append(create_user(f"user.test{user_id:d}@example.org"))

    with Timeit(stdout, "Creating development users"):
        dev_users = [
            create_user(dev_user["email"], dev_user["language"]) for dev_user in defaults.DEV_USERS
        ]

    # Development users own the first forms, so that they find them when logging in.
    if users or dev_users:
        create_forms(stdout, [*dev_users, *users])


class Command(BaseCommand):
    """A management command to create a demo database."""

    help = __doc__

    def add_arguments(self, parser):
        """Add argument to require forcing execution when not in debug mode."""
        parser.add_argument(
            "-f",
            "--force",
            action="store_true",
            default=False,
            help="Force command execution despite DEBUG is set to False",
        )

    def handle(self, *args, **options):
        """Handling of the management command."""
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                (
                    "This command is not meant to be used in production environment "
                    "except you know what you are doing, if so use --force parameter"
                )
            )

        create_demo(self.stdout)
