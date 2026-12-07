"""
Test users API endpoints in the forms core app.
"""

from unittest import mock

import pytest
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.api import serializers

pytestmark = pytest.mark.django_db


def test_api_users_retrieve_me_anonymous():
    """Anonymous users should not be allowed to list users."""
    factories.UserFactory.create_batch(2)
    client = APIClient()
    response = client.get("/api/v1.0/users/me/")
    assert response.status_code == 401
    assert response.json() == {
        "errors": [
            {
                "attr": None,
                "code": "not_authenticated",
                "detail": "Authentication credentials were not provided.",
            },
        ],
        "type": "client_error",
    }


def test_api_users_retrieve_me_authenticated():
    """Authenticated users should be able to retrieve their own user via the "/users/me" path."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    factories.UserFactory.create_batch(2)
    response = client.get(
        "/api/v1.0/users/me/",
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "short_name": user.short_name,
        "language": user.language,
        "last_release_note_seen": None,
    }


def test_api_users_retrieve_me_authenticated_with_release_note():
    """Authenticated users should see their last_release_note_seen value on the "/users/me" path."""
    user = factories.UserFactory(last_release_note_seen="0.11.1")

    client = APIClient()
    client.force_login(user)

    response = client.get("/api/v1.0/users/me/")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "short_name": user.short_name,
        "language": user.language,
        "last_release_note_seen": "0.11.1",
    }


def test_api_users_retrieve_anonymous():
    """Anonymous users should not be allowed to retrieve a user."""
    client = APIClient()
    user = factories.UserFactory()
    response = client.get(f"/api/v1.0/users/{user.id!s}/")

    assert response.status_code == 401
    assert response.json() == {
        "errors": [
            {
                "attr": None,
                "code": "not_authenticated",
                "detail": "Authentication credentials were not provided.",
            },
        ],
        "type": "client_error",
    }


def test_api_users_retrieve_authenticated_self():
    """
    Authenticated users should be allowed to retrieve their own user.
    The returned object should not contain the password.
    """
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.get(
        f"/api/v1.0/users/{user.id!s}/",
    )
    assert response.status_code == 405
    assert response.json() == {
        "errors": [
            {
                "attr": None,
                "code": "method_not_allowed",
                "detail": 'Method "GET" not allowed.',
            },
        ],
        "type": "client_error",
    }


def test_api_users_retrieve_authenticated_other():
    """
    Authenticated users should be able to retrieve another user's detail view with
    limited information.
    """
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    other_user = factories.UserFactory()

    response = client.get(
        f"/api/v1.0/users/{other_user.id!s}/",
    )
    assert response.status_code == 405
    assert response.json() == {
        "errors": [
            {
                "attr": None,
                "code": "method_not_allowed",
                "detail": 'Method "GET" not allowed.',
            },
        ],
        "type": "client_error",
    }


def test_api_users_list_anonymous():
    """Anonymous users cannot search users."""
    factories.UserFactory(email="alice@example.org")

    response = APIClient().get("/api/v1.0/users/?q=alice@example.org")

    assert response.status_code == 401


def test_api_users_list_query_too_short():
    """A query of less than 5 characters finds nothing."""
    factories.UserFactory(email="alice@example.org")
    client = APIClient()
    client.force_login(factories.UserFactory())

    assert client.get("/api/v1.0/users/").json() == []
    assert client.get("/api/v1.0/users/?q=").json() == []
    assert client.get("/api/v1.0/users/?q=alic").json() == []


def test_api_users_list_by_email_tolerates_typos():
    """An email-like query matches by levenshtein distance, closest first."""
    exact = factories.UserFactory(email="alice.martin@example.org")
    typo = factories.UserFactory(email="alice.martn@example.org")
    factories.UserFactory(email="bob.durand@example.org")
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.get("/api/v1.0/users/?q=alice.martin@example.org")

    assert response.status_code == 200
    assert [u["id"] for u in response.json()] == [str(exact.id), str(typo.id)]


def test_api_users_list_by_trigram():
    """A query without @ matches by trigram similarity on the email."""
    alice = factories.UserFactory(email="alice.martin@example.org")
    factories.UserFactory(email="bob.durand@example.net")
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.get("/api/v1.0/users/?q=alice.martin")

    assert [u["id"] for u in response.json()] == [str(alice.id)]


def test_api_users_list_exposes_limited_fields():
    """Only what is needed to pick a user is exposed."""
    alice = factories.UserFactory(email="alice.martin@example.org")
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.get("/api/v1.0/users/?q=alice.martin@example.org")

    assert response.json() == [
        {
            "id": str(alice.id),
            "email": alice.email,
            "full_name": alice.full_name,
            "short_name": alice.short_name,
        }
    ]


def test_api_users_list_excludes_inactive_users():
    """Inactive users are not found."""
    factories.UserFactory(email="alice.martin@example.org", is_active=False)
    client = APIClient()
    client.force_login(factories.UserFactory())

    assert client.get("/api/v1.0/users/?q=alice.martin@example.org").json() == []


def test_api_users_list_excludes_users_of_the_form():
    """With `form_id`, users who already have an access to the form are not listed."""
    form = factories.FormFactory()
    member = factories.UserFactory(email="alice.martin@example.org")
    other = factories.UserFactory(email="alice.martin@example.net")
    factories.FormAccessFactory(form=form, user=member)
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.get(f"/api/v1.0/users/?q=alice.martin&form_id={form.id}")

    assert [u["id"] for u in response.json()] == [str(other.id)]


def test_api_users_list_limited(settings):
    """The number of results is limited."""
    settings.API_USERS_LIST_LIMIT = 2
    for i in range(4):
        factories.UserFactory(email=f"alice.martin{i}@example.org")
    client = APIClient()
    client.force_login(factories.UserFactory())

    assert len(client.get("/api/v1.0/users/?q=alice.martin").json()) == 2


def test_api_users_list_throttled():
    """The search is throttled, the rest of the users API is not."""
    client = APIClient()
    user = factories.UserFactory()
    client.force_login(user)

    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"user_list_burst": "2/minute"}):
        statuses = [client.get("/api/v1.0/users/?q=alice.martin").status_code for _ in range(3)]
        me = client.get("/api/v1.0/users/me/").status_code

    assert statuses == [200, 200, 429]
    assert me == 200


def test_api_users_create_anonymous():
    """Anonymous users should not be able to create users via the API."""
    response = APIClient().post(
        "/api/v1.0/users/",
        {
            "language": "fr-fr",
            "password": "mypassword",
        },
        format="json",
    )
    assert response.status_code == 401
    assert models.User.objects.exists() is False


def test_api_users_create_authenticated():
    """Authenticated users should not be able to create users via the API."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.post(
        "/api/v1.0/users/",
        {
            "language": "fr-fr",
            "password": "mypassword",
        },
        format="json",
    )
    assert response.status_code == 405
    assert models.User.objects.exclude(id=user.id).exists() is False


# --- update ---


def test_api_users_update_anonymous():
    """Anonymous users should not be able to update users via the API."""
    user = factories.UserFactory()

    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = serializers.UserSerializer(instance=factories.UserFactory()).data

    response = APIClient().put(
        f"/api/v1.0/users/{user.id!s}/",
        new_user_values,
        format="json",
    )

    assert response.status_code == 401
    assert response.json() == {
        "errors": [
            {
                "attr": None,
                "code": "not_authenticated",
                "detail": "Authentication credentials were not provided.",
            },
        ],
        "type": "client_error",
    }

    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        assert value == old_user_values[key]


def test_api_users_update_authenticated_self():
    """
    Authenticated users should be able to update their own user but only "language"
    and "timezone" fields.
    """
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = dict(serializers.UserSerializer(instance=factories.UserFactory()).data)

    response = client.put(
        f"/api/v1.0/users/{user.id!s}/",
        new_user_values,
        format="json",
    )

    assert response.status_code == 200
    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        if key in ["language", "timezone"]:
            assert value == new_user_values[key]
        else:
            assert value == old_user_values[key]


def test_api_users_update_authenticated_other():
    """Authenticated users should not be allowed to update other users."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    user = factories.UserFactory()
    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = serializers.UserSerializer(instance=factories.UserFactory()).data

    response = client.put(
        f"/api/v1.0/users/{user.id!s}/",
        new_user_values,
        format="json",
    )

    assert response.status_code == 403
    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        assert value == old_user_values[key]


def test_api_users_patch_anonymous():
    """Anonymous users should not be able to patch users via the API."""
    user = factories.UserFactory()

    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = dict(serializers.UserSerializer(instance=factories.UserFactory()).data)

    for key, new_value in new_user_values.items():
        response = APIClient().patch(
            f"/api/v1.0/users/{user.id!s}/",
            {key: new_value},
            format="json",
        )
        assert response.status_code == 401
        assert response.json() == {
            "errors": [
                {
                    "attr": None,
                    "code": "not_authenticated",
                    "detail": "Authentication credentials were not provided.",
                },
            ],
            "type": "client_error",
        }

    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        assert value == old_user_values[key]


def test_api_users_patch_authenticated_self():
    """
    Authenticated users should be able to patch their own user but only "language",
    "timezone" and "last_release_note_seen" fields.
    """
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = dict(
        serializers.UserSerializer(
            instance=factories.UserFactory(last_release_note_seen="1.2.3")
        ).data
    )

    for key, new_value in new_user_values.items():
        response = client.patch(
            f"/api/v1.0/users/{user.id!s}/",
            {key: new_value},
            format="json",
        )
        assert response.status_code == 200

    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        if key in ["language", "timezone", "last_release_note_seen"]:
            assert value == new_user_values[key]
        else:
            assert value == old_user_values[key]


@pytest.mark.parametrize(
    "value",
    [
        "<script>alert('xss')</script>",
        "v1.2.3",
        "1.2",
        "abc",
        "1.2.3.4",
        "../etc/passwd",
        "",
    ],
)
def test_api_users_patch_last_release_note_seen_invalid(value):
    """Patching last_release_note_seen with an invalid value should return 400."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.patch(
        f"/api/v1.0/users/{user.id!s}/",
        {"last_release_note_seen": value},
        format="json",
    )

    assert response.status_code == 400
    user.refresh_from_db()
    assert user.last_release_note_seen is None


@pytest.mark.parametrize(
    "value",
    [
        "0.11.1",
        "1.0.0",
        "12.345.6",
    ],
)
def test_api_users_patch_last_release_note_seen_valid(value):
    """Patching last_release_note_seen with a valid semver value should succeed."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.patch(
        f"/api/v1.0/users/{user.id!s}/",
        {"last_release_note_seen": value},
        format="json",
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.last_release_note_seen == value


def test_api_users_patch_authenticated_other():
    """Authenticated users should not be allowed to patch other users."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    user = factories.UserFactory()
    old_user_values = dict(serializers.UserSerializer(instance=user).data)
    new_user_values = dict(serializers.UserSerializer(instance=factories.UserFactory()).data)

    for key, new_value in new_user_values.items():
        response = client.put(
            f"/api/v1.0/users/{user.id!s}/",
            {key: new_value},
            format="json",
        )
        assert response.status_code == 403

    user.refresh_from_db()
    user_values = dict(serializers.UserSerializer(instance=user).data)
    for key, value in user_values.items():
        assert value == old_user_values[key]


## --- Delete ---


def test_api_users_delete_list_anonymous():
    """Anonymous users should not be allowed to delete a list of users."""
    factories.UserFactory.create_batch(2)

    client = APIClient()
    response = client.delete("/api/v1.0/users/")

    assert response.status_code == 401
    assert models.User.objects.count() == 2


def test_api_users_delete_list_authenticated():
    """Authenticated users should not be allowed to delete a list of users."""
    factories.UserFactory.create_batch(2)
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.delete(
        "/api/v1.0/users/",
    )

    assert response.status_code == 405
    assert models.User.objects.count() == 3


def test_api_users_delete_anonymous():
    """Anonymous users should not be allowed to delete a user."""
    user = factories.UserFactory()

    response = APIClient().delete(f"/api/v1.0/users/{user.id!s}/")

    assert response.status_code == 401
    assert models.User.objects.count() == 1


def test_api_users_delete_authenticated():
    """
    Authenticated users should not be allowed to delete a user other than themselves.
    """
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    other_user = factories.UserFactory()

    response = client.delete(
        f"/api/v1.0/users/{other_user.id!s}/",
    )

    assert response.status_code == 405
    assert models.User.objects.count() == 2


def test_api_users_delete_self():
    """Authenticated users should not be able to delete their own user."""
    user = factories.UserFactory()

    client = APIClient()
    client.force_login(user)

    response = client.delete(
        f"/api/v1.0/users/{user.id!s}/",
    )

    assert response.status_code == 405
    assert models.User.objects.count() == 1
