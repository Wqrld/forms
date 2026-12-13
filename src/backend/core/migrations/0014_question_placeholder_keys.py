from django.db import migrations

from core.keys import PLACEHOLDER_KEY_RE, generate_key


def rename_placeholder_keys(apps, schema_editor):
    """Give questions whose key is `question_N` a key from their title, unless published with it."""
    question_model = apps.get_model("core", "Question")
    form_model = apps.get_model("core", "Form")
    for form in form_model.objects.filter(questions__key__startswith="question").distinct():
        frozen = set()
        if form.current_version_id:
            version = apps.get_model("core", "FormVersion").objects.get(pk=form.current_version_id)
            frozen = {
                (item["id"], item.get("key")) for item in version.schema.get("questions", [])
            }
        questions = list(question_model.objects.filter(form=form).order_by("position", "created_at"))
        taken = {question.key for question in questions if question.key}
        for question in questions:
            if (
                not question.key
                or not PLACEHOLDER_KEY_RE.match(question.key)
                or not question.title.strip()
                or (str(question.id), question.key) in frozen
            ):
                continue
            new_key = generate_key(question.title, taken - {question.key})
            if new_key != question.key:
                taken.discard(question.key)
                taken.add(new_key)
                question.key = new_key
                question.save(update_fields=["key"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0013_form_schedule"),
    ]

    operations = [
        migrations.RunPython(rename_placeholder_keys, migrations.RunPython.noop),
    ]
