from django.contrib.postgres.operations import CreateExtension, TrigramExtension
from django.db import migrations


class Migration(migrations.Migration):
    """Extensions used by the users search (trigram similarity and levenshtein distance)."""

    dependencies = [
        ("core", "0003_unaccent_postgres_extension"),
    ]

    operations = [
        TrigramExtension(),
        CreateExtension("fuzzystrmatch"),
    ]
