"""Read the responses of a form across its versions: columns, summary and table rows."""

from collections import defaultdict

from django.db.models.fields.json import KeyTextTransform
from django.utils.translation import gettext as _

from core.questions import get_question_type


def get_columns(versions):
    """
    Answerable questions of all the `versions` of a form (latest first): the union of their
    questions, ordered by the latest version that has them, as serialised in that version.
    Questions that the latest version no longer has are flagged `deleted`.
    """
    columns = {}
    for version in versions:
        for question in version.schema["questions"]:
            if get_question_type(question["type"]).answerable:
                columns.setdefault(question["id"], question)
    current_ids = (
        {question["id"] for question in versions[0].schema["questions"]} if versions else ()
    )
    return [{**question, "deleted": id_ not in current_ids} for id_, question in columns.items()]


def get_hidden_fields(versions):
    """Hidden field keys of all the `versions` of a form (latest first), without duplicates."""
    keys = {}
    for version in versions:
        keys.update(dict.fromkeys(version.schema["settings"].get("hidden_fields", [])))
    return list(keys)


def get_title(column):
    """Title of a column, marked if its question was deleted."""
    suffix = f" {_('(deleted)')}" if column["deleted"] else ""
    return f"{column['title']}{suffix}"


def get_questions_by_version(versions):
    """Questions of each version by id: {version pk: {question id: question}}."""
    return {
        version.pk: {question["id"]: question for question in version.schema["questions"]}
        for version in versions
    }


def summarize(form):
    """Aggregate the answers of every question of the form, using the question type registry."""
    versions = list(form.versions.all())
    columns = get_columns(versions)
    questions_by_version = get_questions_by_version(versions)
    types = {column["id"]: column["type"] for column in columns}
    values = defaultdict(list)
    count = 0
    rows = form.responses.order_by("number").values_list("form_version_id", "answers")
    for version_id, answers in rows.iterator():
        count += 1
        for question_id, value in answers.items():
            # The type of a question may have changed since: its old answers don't fit.
            question = questions_by_version[version_id][question_id]
            if question["type"] == types[question_id]:
                values[question_id].append(value)
    return {
        "response_count": count,
        "questions": [
            {
                "id": column["id"],
                "type": column["type"],
                "title": get_title(column),
                **get_question_type(column["type"]).aggregate(column, values[column["id"]]),
            }
            for column in columns
        ],
    }


TEXT_TYPES = ("short_text", "long_text", "email")


def get_text_column(form, question_id):
    """
    Column of a question of the form whose answers are text: None if the form has no such
    question, False if its type is not a text type.
    """
    for column in get_columns(list(form.versions.all())):
        if column["id"] == question_id:
            return column if column["type"] in TEXT_TYPES else False
    return None


def filter_texts(form, question_id, search=""):
    """Responses that answered the question, newest first, as dicts with the answer as `text`."""
    queryset = (
        form.responses.filter(answers__has_key=question_id)
        .annotate(text=KeyTextTransform(question_id, "answers"))
        .exclude(text="")
    )
    if search:
        queryset = queryset.filter(text__icontains=search)
    return queryset.order_by("-number").values("id", "number", "submitted_at", "text")


def iter_table(form):
    """Yield the header then a row per response of the form, oldest first."""
    versions = list(form.versions.all())
    columns = get_columns(versions)
    questions_by_version = get_questions_by_version(versions)
    hidden_fields = get_hidden_fields(versions)
    yield [
        "#",
        _("Submitted at"),
        _("Email"),
        *(get_title(column) for column in columns),
        *hidden_fields,
    ]
    for response in form.responses.order_by("number").iterator():
        questions = questions_by_version[response.form_version_id]
        row = [
            response.number,
            response.submitted_at.isoformat(timespec="seconds"),
            response.respondent_email or "",
        ]
        for column in columns:
            value = response.answers.get(column["id"])
            if value is None:
                row.append("")
            else:
                question = questions[column["id"]]
                row.append(get_question_type(question["type"]).export_value(question, value))
        row.extend(response.hidden_values.get(key, "") for key in hidden_fields)
        yield row
