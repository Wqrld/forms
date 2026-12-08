"""Sentry helpers: error reports must never carry what respondents typed."""

FILTERED = "[Filtered]"
SENSITIVE_KEYS = frozenset({"answers", "hidden", "respondent_email", "hidden_values"})


def _scrub(value, depth=0):
    """Replace the sensitive keys of a JSON-like value, at any depth (bounded)."""
    if depth > 20:
        return FILTERED
    if isinstance(value, dict):
        return {
            key: FILTERED if key in SENSITIVE_KEYS else _scrub(item, depth + 1)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_scrub(item, depth + 1) for item in value]
    return value


def scrub_event(event, hint):  # pylint: disable=unused-argument
    """`before_send` hook: drop request bodies and the answers found in any other part."""
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("data", None)
        request.pop("cookies", None)
    return _scrub(event)
