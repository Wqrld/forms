"""Keys: the stable, URL-friendly names of questions and hidden fields (`?p.<key>=…`)."""

import re

from django.utils.text import slugify

KEY_MAX_LENGTH = 64
# Lowercase letters, digits, `_` and `-`; starts with a letter or a digit.
KEY_PATTERN = r"^[a-z0-9][a-z0-9_-]*$"
KEY_RE = re.compile(KEY_PATTERN)
DEFAULT_KEY = "question"
# What a key looks like when it was generated from an empty title (`question`, `question_2`...).
PLACEHOLDER_KEY_RE = re.compile(rf"^{DEFAULT_KEY}(_\d+)?$")


def generate_key(title, taken=()):
    """
    A key from a title: unaccented, lowercase, words joined by `_` (`Your e-mail` ->
    `your_e_mail`), at most 64 characters. If `taken` has it, a numeric suffix is added:
    `your_e_mail_2`, `your_e_mail_3`...
    """
    base = slugify(title or "").replace("-", "_")[:KEY_MAX_LENGTH].strip("_") or DEFAULT_KEY
    key, number = base, 1
    while key in taken:
        number += 1
        suffix = f"_{number}"
        key = f"{base[: KEY_MAX_LENGTH - len(suffix)]}{suffix}"
    return key
