"""Users with every kind of access to a form, to write role x ability matrix tests."""

from rest_framework.test import APIClient

from core import factories, models

ACTORS = [
    "anonymous",
    "stranger",
    "anonymous_link_reader",
    "anonymous_link_editor",
    "stranger_link_editor",
    "reader",
    "editor",
    "administrator",
    "owner",
    "team_editor",
]

# Actors by the ability they have on a (not deleted) form.
CAN_RETRIEVE = set(ACTORS) - {"anonymous", "stranger"}
CAN_UPDATE = {
    "anonymous_link_editor",
    "stranger_link_editor",
    "editor",
    "administrator",
    "owner",
    "team_editor",
}
# Abilities that need to be logged in.
CAN_DUPLICATE = CAN_RETRIEVE - {"anonymous_link_reader", "anonymous_link_editor"}
CAN_MANAGE = {"administrator", "owner"}
CAN_OWN = {"owner"}
# Responses hold personal data: only explicit accesses grant them, never the edit link.
CAN_LIST_RESPONSES = {"reader", "editor", "administrator", "owner", "team_editor"}
CAN_DELETE_RESPONSES = CAN_MANAGE


def get_client(actor, form):
    """Return an API client for the actor, after giving them their access to the form."""
    client = APIClient()
    if actor.startswith("anonymous"):
        if actor != "anonymous":
            form.link_reach, form.link_role = models.LinkReachChoices.PUBLIC, actor[-6:]
            form.save()
        return client

    user = factories.UserFactory()
    client.force_authenticate(user)  # keeps the teams set on the user
    if actor == "stranger_link_editor":
        form.link_reach, form.link_role = models.LinkReachChoices.AUTHENTICATED, "editor"
        form.save()
    elif actor == "team_editor":
        user.teams = ["team-a"]
        factories.FormAccessFactory(form=form, user=None, team="team-a", role="editor")
    elif actor != "stranger":
        factories.FormAccessFactory(form=form, user=user, role=actor)
    return client


def expected_status(actor, allowed, success=200):
    """Status of a request: success if the actor is allowed, else 401 (anonymous) or 403."""
    if actor in allowed:
        return success
    return 401 if actor.startswith("anonymous") else 403
