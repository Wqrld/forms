"""
Django settings for the forms project.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/5.2/ref/settings/
"""

import os
import tomllib
from socket import gethostbyname, gethostname

from django.utils.translation import gettext_lazy as _

import dj_database_url
import posthog
import sentry_sdk
from configurations import Configuration, values
from corsheaders.defaults import default_headers
from lasuite.configuration.values import SecretFileValue
from sentry_sdk.integrations.django import DjangoIntegration

from forms_project.sentry import scrub_event

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join("/", "data"))


def get_release():
    """
    Get the current release of the application
    """
    try:
        with open(os.path.join(BASE_DIR, "pyproject.toml"), "rb") as f:
            pyproject_data = tomllib.load(f)
        return pyproject_data["project"]["version"]
    except (FileNotFoundError, KeyError):
        return "NA"  # Default: not available


class Base(Configuration):
    """
    This is the base configuration every configuration (aka environment) should inherit from. It
    is recommended to configure third-party applications by creating a configuration mixins in
    ./configurations and compose the Base configuration with those mixins.

    It depends on an environment variable that SHOULD be defined:

    * DJANGO_SECRET_KEY

    You may also want to override default configuration by setting the following environment
    variables:

    * SENTRY_DSN
    * DB_NAME
    * DB_HOST
    * DB_PASSWORD
    * DB_USER
    """

    DEBUG = False
    LOAD_E2E_URLS = False
    USE_SWAGGER = False

    API_VERSION = "v1.0"

    # Security
    ALLOWED_HOSTS = values.ListValue([])
    SECRET_KEY = SecretFileValue(None)

    # Application definition
    ROOT_URLCONF = "forms_project.urls"
    WSGI_APPLICATION = "forms_project.wsgi.application"

    # Database
    DATABASES = {
        "default": dj_database_url.config()
        if os.environ.get("DATABASE_URL")
        else {
            "ENGINE": values.Value(
                "django.db.backends.postgresql",
                environ_name="DB_ENGINE",
                environ_prefix=None,
            ),
            "NAME": values.Value("forms", environ_name="DB_NAME", environ_prefix=None),
            "USER": values.Value("forms", environ_name="DB_USER", environ_prefix=None),
            "PASSWORD": SecretFileValue("pass", environ_name="DB_PASSWORD", environ_prefix=None),
            "HOST": values.Value("localhost", environ_name="DB_HOST", environ_prefix=None),
            "PORT": values.Value(5432, environ_name="DB_PORT", environ_prefix=None),
        }
    }
    DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

    # Static files (CSS, JavaScript, Images)
    STATIC_URL = "/static/"
    STATIC_ROOT = os.path.join(DATA_DIR, "static")
    MEDIA_URL = "/media/"
    MEDIA_ROOT = os.path.join(DATA_DIR, "media")

    STORAGES = {
        "default": {
            "BACKEND": values.Value(
                "storages.backends.s3.S3Storage",
                environ_name="STORAGES_DEFAULT_BACKEND",
                environ_prefix=None,
            ),
        },
        "staticfiles": {
            "BACKEND": values.Value(
                "whitenoise.storage.CompressedManifestStaticFilesStorage",
                environ_name="STORAGES_STATICFILES_BACKEND",
            ),
        },
    }

    # Posthog
    POSTHOG_KEY = SecretFileValue(None, environ_name="POSTHOG_KEY", environ_prefix=None)
    POSTHOG_HOST = values.Value(
        "https://eu.i.posthog.com", environ_name="POSTHOG_HOST", environ_prefix=None
    )

    # Media
    AWS_S3_ENDPOINT_URL = values.Value(environ_name="AWS_S3_ENDPOINT_URL", environ_prefix=None)
    AWS_S3_ACCESS_KEY_ID = SecretFileValue(environ_name="AWS_S3_ACCESS_KEY_ID", environ_prefix=None)
    AWS_S3_SECRET_ACCESS_KEY = SecretFileValue(
        environ_name="AWS_S3_SECRET_ACCESS_KEY", environ_prefix=None
    )
    AWS_S3_REGION_NAME = values.Value(environ_name="AWS_S3_REGION_NAME", environ_prefix=None)
    AWS_STORAGE_BUCKET_NAME = values.Value(
        "forms-media-storage",
        environ_name="AWS_STORAGE_BUCKET_NAME",
        environ_prefix=None,
    )
    AWS_S3_SIGNATURE_VERSION = values.Value(
        "s3v4",
        environ_name="AWS_S3_SIGNATURE_VERSION",
        environ_prefix=None,
    )
    AWS_S3_DOMAIN_REPLACE = values.Value(
        environ_name="AWS_S3_DOMAIN_REPLACE",
        environ_prefix=None,
    )

    # Internationalization
    # https://docs.djangoproject.com/en/5.2/topics/i18n/

    # Languages
    LANGUAGE_CODE = values.Value("en-us")
    LANGUAGE_COOKIE_NAME = "forms_language"  # cookie & language is set from frontend

    # Careful! Languages should be ordered by priority, as this tuple is used to get
    # fallback/default languages throughout the app.
    LANGUAGES = values.SingleNestedTupleValue(
        (
            ("en-us", _("English")),
            ("fr-fr", _("French")),
            ("de-de", _("German")),
            ("nl-nl", _("Dutch")),
        )
    )

    LOCALE_PATHS = (os.path.join(BASE_DIR, "locale"),)

    TIME_ZONE = "UTC"
    USE_I18N = True
    USE_TZ = True

    # Templates
    TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [os.path.join(BASE_DIR, "templates")],
            "OPTIONS": {
                "context_processors": [
                    "django.contrib.auth.context_processors.auth",
                    "django.contrib.messages.context_processors.messages",
                    "django.template.context_processors.csrf",
                    "django.template.context_processors.debug",
                    "django.template.context_processors.i18n",
                    "django.template.context_processors.media",
                    "django.template.context_processors.request",
                    "django.template.context_processors.tz",
                ],
                "loaders": [
                    "django.template.loaders.filesystem.Loader",
                    "django.template.loaders.app_directories.Loader",
                ],
            },
        },
    ]

    MIDDLEWARE = [
        "django.middleware.security.SecurityMiddleware",
        "whitenoise.middleware.WhiteNoiseMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.middleware.locale.LocaleMiddleware",
        "django.middleware.clickjacking.XFrameOptionsMiddleware",
        "corsheaders.middleware.CorsMiddleware",
        "django.middleware.common.CommonMiddleware",
        "django.middleware.csrf.CsrfViewMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
        "django.contrib.messages.middleware.MessageMiddleware",
        "dockerflow.django.middleware.DockerflowMiddleware",
    ]

    AUTHENTICATION_BACKENDS = [
        "django.contrib.auth.backends.ModelBackend",
        "core.authentication.backends.OIDCAuthenticationBackend",
    ]

    # Django applications from the highest priority to the lowest
    INSTALLED_APPS = [
        "core",
        "drf_spectacular",
        "drf_standardized_errors",
        # Third party apps
        "corsheaders",
        "django_filters",
        "dockerflow.django",
        "rest_framework",
        # Django
        "django.contrib.admin",
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "django.contrib.postgres",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
        # OIDC third party
        "mozilla_django_oidc",
    ]

    # Cache
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": values.Value(
                "redis://redis:6379/0",
                environ_name="REDIS_URL",
                environ_prefix=None,
            ),
            "TIMEOUT": values.IntegerValue(
                30,  # timeout in seconds
                environ_name="CACHES_DEFAULT_TIMEOUT",
                environ_prefix=None,
            ),
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
            },
            "KEY_PREFIX": values.Value(
                "forms",
                environ_name="CACHES_DEFAULT_KEY_PREFIX",
                environ_prefix=None,
            ),
        },
        "session": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": values.Value(
                "redis://redis:6379/0",
                environ_name="REDIS_URL",
                environ_prefix=None,
            ),
            "TIMEOUT": values.IntegerValue(
                30,  # timeout in seconds
                environ_name="CACHES_SESSION_TIMEOUT",
                environ_prefix=None,
            ),
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
            },
        },
    }

    REST_FRAMEWORK = {
        "DEFAULT_AUTHENTICATION_CLASSES": (
            "mozilla_django_oidc.contrib.drf.OIDCAuthentication",
            "rest_framework.authentication.SessionAuthentication",
        ),
        "DEFAULT_PARSER_CLASSES": [
            "core.parsers.LimitedJSONParser",
        ],
        "DEFAULT_RENDERER_CLASSES": [
            # 🔒️ Disable BrowsableAPIRenderer which provides forms allowing a user to
            # see all the data in the database (ie a serializer with a ForeignKey field
            # will generate a form with a field with all possible values of the FK).
            "rest_framework.renderers.JSONRenderer",
        ],
        "EXCEPTION_HANDLER": "core.api.exception_handler",
        "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
        "PAGE_SIZE": 20,
        "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
        "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
        "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
        # Number of reverse proxies in front of Django: only the X-Forwarded-For entries they
        # add are trusted to identify the client (None: trust the whole header, spoofable).
        "NUM_PROXIES": values.IntegerValue(
            None, environ_name="DJANGO_NUM_PROXIES", environ_prefix=None
        ),
        "DEFAULT_THROTTLE_RATES": {
            # Respondent submissions, per IP and per form (see docs/plan/08-security-privacy.md)
            "response_submit": values.Value(
                default="30/minute",
                environ_name="THROTTLE_RESPONSE_SUBMIT",
                environ_prefix=None,
            ),
            "response_submit_form": values.Value(
                default="600/minute",
                environ_name="THROTTLE_RESPONSE_SUBMIT_FORM",
                environ_prefix=None,
            ),
            "user_list_sustained": values.Value(
                default="180/hour",
                environ_name="API_USERS_LIST_THROTTLE_RATE_SUSTAINED",
                environ_prefix=None,
            ),
            "user_list_burst": values.Value(
                default="30/minute",
                environ_name="API_USERS_LIST_THROTTLE_RATE_BURST",
                environ_prefix=None,
            ),
            "regenerate_slug": values.Value(
                default="5/minute",
                environ_name="THROTTLE_REGENERATE_SLUG",
                environ_prefix=None,
            ),
            "export": values.Value(
                default="10/hour",
                environ_name="THROTTLE_EXPORT",
                environ_prefix=None,
            ),
            "invitation": values.Value(
                default="50/hour",
                environ_name="THROTTLE_INVITATION",
                environ_prefix=None,
            ),
            "invitation_daily": values.Value(
                default="250/day",
                environ_name="THROTTLE_INVITATION_DAILY",
                environ_prefix=None,
            ),
        },
    }

    SPECTACULAR_SETTINGS = {
        "TITLE": "Forms API",
        "DESCRIPTION": "This is the Forms API schema.",
        "VERSION": "1.0.0",
        "SERVE_INCLUDE_SCHEMA": False,
        "ENABLE_DJANGO_DEPLOY_CHECK": values.BooleanValue(
            default=False,
            environ_name="SPECTACULAR_SETTINGS_ENABLE_DJANGO_DEPLOY_CHECK",
        ),
        "COMPONENT_SPLIT_REQUEST": True,
        # OTHER SETTINGS
        "SWAGGER_UI_DIST": "SIDECAR",  # shorthand to use the sidecar instead
        "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
        "REDOC_DIST": "SIDECAR",
    }

    # Mail
    EMAIL_BACKEND = values.Value("django.core.mail.backends.smtp.EmailBackend")
    EMAIL_BRAND_NAME = values.Value(None)
    EMAIL_HOST = values.Value(None)
    EMAIL_HOST_USER = values.Value(None)
    EMAIL_HOST_PASSWORD = SecretFileValue(None)
    EMAIL_LOGO_IMG = values.Value(None)
    EMAIL_PORT = values.PositiveIntegerValue(None)
    EMAIL_URL_APP = values.Value(None)
    EMAIL_USE_TLS = values.BooleanValue(False)
    EMAIL_USE_SSL = values.BooleanValue(False)
    EMAIL_FROM = values.Value("from@example.com")

    AUTH_USER_MODEL = "core.User"
    API_USERS_LIST_LIMIT = values.PositiveIntegerValue(
        default=5, environ_name="API_USERS_LIST_LIMIT", environ_prefix=None
    )
    INVITATION_VALIDITY_DURATION = values.PositiveIntegerValue(
        604800, environ_name="INVITATION_VALIDITY_DURATION", environ_prefix=None
    )  # 7 days, in seconds

    # CORS
    CORS_ALLOW_CREDENTIALS = True
    CORS_ALLOW_ALL_ORIGINS = values.BooleanValue(False)
    CORS_ALLOWED_ORIGINS = values.ListValue([])
    CORS_ALLOWED_ORIGIN_REGEXES = values.ListValue([])
    # The editor sends `If-Match` (draft revision) on its writes: it needs a CORS preflight OK.
    CORS_ALLOW_HEADERS = (*default_headers, "if-match")

    # Sentry
    SENTRY_DSN = values.Value(None, environ_name="SENTRY_DSN", environ_prefix=None)

    # Frontend
    # Unlike Drive, the La Suite "default" theme is the fallback: DSFR/ANCT themes are reserved
    # for French State services and only selected by operators.
    FRONTEND_THEME = values.Value("default", environ_name="FRONTEND_THEME", environ_prefix=None)
    FRONTEND_MORE_LINK = values.Value(
        None,
        environ_name="FRONTEND_MORE_LINK",
        environ_prefix=None,
    )
    FRONTEND_HIDE_GAUFRE = values.BooleanValue(
        default=False, environ_name="FRONTEND_HIDE_GAUFRE", environ_prefix=None
    )
    FRONTEND_SILENT_LOGIN_ENABLED = values.BooleanValue(
        default=False, environ_name="FRONTEND_SILENT_LOGIN_ENABLED", environ_prefix=None
    )
    FRONTEND_EXTERNAL_HOME_URL = values.Value(
        None, environ_name="FRONTEND_EXTERNAL_HOME_URL", environ_prefix=None
    )
    FRONTEND_RELEASE_NOTE_ENABLED = values.BooleanValue(
        default=True, environ_name="FRONTEND_RELEASE_NOTE_ENABLED", environ_prefix=None
    )
    FRONTEND_CSS_URL = values.Value(None, environ_name="FRONTEND_CSS_URL", environ_prefix=None)
    FRONTEND_JS_URL = values.Value(None, environ_name="FRONTEND_JS_URL", environ_prefix=None)
    THEME_CUSTOMIZATION_FILE_PATH = values.Value(
        os.path.join(BASE_DIR, "forms_project/configuration/theme/default.json"),
        environ_name="THEME_CUSTOMIZATION_FILE_PATH",
        environ_prefix=None,
    )
    THEME_CUSTOMIZATION_CACHE_TIMEOUT = values.Value(
        60 * 60 * 24,
        environ_name="THEME_CUSTOMIZATION_CACHE_TIMEOUT",
        environ_prefix=None,
    )

    # Forms
    MAX_PAGE_SIZE = values.PositiveIntegerValue(
        200, environ_name="MAX_PAGE_SIZE", environ_prefix=None
    )
    TRASHBIN_CUTOFF_DAYS = values.PositiveIntegerValue(
        30, environ_name="TRASHBIN_CUTOFF_DAYS", environ_prefix=None
    )
    FORMS_MAX_QUESTIONS = values.PositiveIntegerValue(
        300, environ_name="FORMS_MAX_QUESTIONS", environ_prefix=None
    )
    FORMS_ALLOW_PUBLIC_RESPONSES = values.BooleanValue(
        default=True, environ_name="FORMS_ALLOW_PUBLIC_RESPONSES", environ_prefix=None
    )
    # Responses a form accepts before it counts as closed (None: unlimited).
    FORMS_MAX_RESPONSES_PER_FORM = values.IntegerValue(
        100000, environ_name="FORMS_MAX_RESPONSES_PER_FORM", environ_prefix=None
    )
    # Longest accepted body of a request, in bytes (`DATA_UPLOAD_MAX_MEMORY_SIZE` in Django).
    DATA_UPLOAD_MAX_MEMORY_SIZE = values.PositiveIntegerValue(
        1024 * 1024, environ_name="DATA_UPLOAD_MAX_MEMORY_SIZE", environ_prefix=None
    )

    # Drive integration (responses spreadsheet, see doc 06)
    DRIVE_INTEGRATION_ENABLED = values.BooleanValue(
        default=False, environ_name="DRIVE_INTEGRATION_ENABLED", environ_prefix=None
    )
    # How Forms writes to Drive: `direct` (offline refresh token sent to Drive) or, in
    # development and tests only, `fake` (files are kept in the media storage of Forms).
    DRIVE_AUTH_MODE = values.Value("direct", environ_name="DRIVE_AUTH_MODE", environ_prefix=None)
    DRIVE_API_URL = values.Value(None, environ_name="DRIVE_API_URL", environ_prefix=None)
    DRIVE_APP_URL = values.Value(None, environ_name="DRIVE_APP_URL", environ_prefix=None)
    # Name of the folder created in the main workspace of the user for the spreadsheets.
    DRIVE_FOLDER_NAME = values.Value("Forms", environ_name="DRIVE_FOLDER_NAME", environ_prefix=None)
    # Fernet key of the stored Drive tokens (derived from SECRET_KEY when unset).
    DRIVE_TOKEN_ENCRYPTION_KEY = SecretFileValue(
        None, environ_name="DRIVE_TOKEN_ENCRYPTION_KEY", environ_prefix=None
    )
    # Extra scopes asked with `openid offline_access` when the user connects Drive (the scope
    # that lets a Forms token call Drive, if the IdP needs one), space separated.
    DRIVE_OIDC_EXTRA_SCOPES = values.Value(
        "", environ_name="DRIVE_OIDC_EXTRA_SCOPES", environ_prefix=None
    )
    # RFC 7009 endpoint where the refresh token is revoked when the user disconnects (optional).
    DRIVE_OIDC_REVOCATION_ENDPOINT = values.Value(
        None, environ_name="DRIVE_OIDC_REVOCATION_ENDPOINT", environ_prefix=None
    )
    # Seconds a change waits for the next ones before the spreadsheet is rewritten.
    DRIVE_SYNC_DEBOUNCE_SECONDS = values.PositiveIntegerValue(
        30, environ_name="DRIVE_SYNC_DEBOUNCE_SECONDS", environ_prefix=None
    )
    # Failed syncs in a row after which the link is paused and its owner told.
    DRIVE_SYNC_MAX_FAILURES = values.PositiveIntegerValue(
        10, environ_name="DRIVE_SYNC_MAX_FAILURES", environ_prefix=None
    )
    # Largest file written to Drive, in bytes (Drive's own DATA_UPLOAD_MAX_MEMORY_SIZE).
    DRIVE_MAX_FILE_SIZE = values.PositiveIntegerValue(
        20 * 1024 * 1024, environ_name="DRIVE_MAX_FILE_SIZE", environ_prefix=None
    )

    # Response notifications (see docs/plan/05-email-notifications.md)
    NOTIFY_BURST_THRESHOLD = values.PositiveIntegerValue(
        20, environ_name="NOTIFY_BURST_THRESHOLD", environ_prefix=None
    )
    # Seconds covered by the burst counter and by one summary mail
    NOTIFY_BURST_WINDOW = values.PositiveIntegerValue(
        600, environ_name="NOTIFY_BURST_WINDOW", environ_prefix=None
    )
    # Local hour (of each user's timezone) at which the daily digest is sent
    NOTIFICATION_DIGEST_HOUR = values.IntegerValue(
        8, environ_name="NOTIFICATION_DIGEST_HOUR", environ_prefix=None
    )
    NOTIFICATION_UNSUBSCRIBE_MAX_AGE = values.PositiveIntegerValue(
        60 * 60 * 24 * 90, environ_name="NOTIFICATION_UNSUBSCRIBE_MAX_AGE", environ_prefix=None
    )

    # Who gets a copy of their answers: `verified_only` (the signed-in respondent, at the email
    # of their account) or `any` (also typed addresses, rate limited, never on public forms).
    FORMS_RESPONDENT_RECEIPT_MODE = values.Value(
        "verified_only", environ_name="FORMS_RESPONDENT_RECEIPT_MODE", environ_prefix=None
    )
    # Exports of more responses than this are prepared by a worker and sent by email; the files
    # are kept `FORMS_EXPORT_RETENTION_HOURS` hours.
    FORMS_EXPORT_ASYNC_THRESHOLD = values.PositiveIntegerValue(
        5000, environ_name="FORMS_EXPORT_ASYNC_THRESHOLD", environ_prefix=None
    )
    FORMS_EXPORT_RETENTION_HOURS = values.PositiveIntegerValue(
        24, environ_name="FORMS_EXPORT_RETENTION_HOURS", environ_prefix=None
    )
    FORMS_RECEIPT_RATE_PER_RECIPIENT = values.PositiveIntegerValue(
        3, environ_name="FORMS_RECEIPT_RATE_PER_RECIPIENT", environ_prefix=None
    )
    FORMS_RECEIPT_RATE_PER_FORM = values.PositiveIntegerValue(
        100, environ_name="FORMS_RECEIPT_RATE_PER_FORM", environ_prefix=None
    )

    # Celery
    CELERY_BROKER_URL = values.Value("redis://redis:6379/0")
    CELERY_BROKER_TRANSPORT_OPTIONS = values.DictValue({})
    # Mails go through their own queue: the workers must consume it (`-Q celery,mail`).
    CELERY_TASK_ROUTES = values.DictValue({"core.tasks.mail.*": {"queue": "mail"}})
    CELERY_BEAT_SCHEDULE = {
        # Safety net of the debounced Drive syncs (a lost task, a worker restart).
        "sync-dirty-drive-sheets": {
            "task": "core.drive.sync.sync_dirty_drive_sheets",
            "schedule": 15 * 60,
        },
        # Each run mails the digests of the users for whom it is `NOTIFICATION_DIGEST_HOUR` now.
        "send-daily-digests": {
            "task": "core.tasks.mail.send_daily_digests",
            "schedule": 60 * 60,
        },
        "delete-expired-exports": {
            "task": "core.tasks.exports.delete_expired_exports",
            "schedule": 60 * 60,
        },
    }

    # Session
    SESSION_ENGINE = "django.contrib.sessions.backends.cache"
    SESSION_CACHE_ALIAS = "session"
    SESSION_COOKIE_AGE = 60 * 60 * 12

    # OIDC - Authorization Code Flow
    OIDC_CREATE_USER = values.BooleanValue(
        default=True,
        environ_name="OIDC_CREATE_USER",
    )
    OIDC_AUTHENTICATE_CLASS = "lasuite.oidc_login.views.OIDCAuthenticationRequestView"
    OIDC_CALLBACK_CLASS = "lasuite.oidc_login.views.OIDCAuthenticationCallbackView"
    OIDC_RP_SIGN_ALGO = values.Value("RS256", environ_name="OIDC_RP_SIGN_ALGO", environ_prefix=None)
    OIDC_RP_CLIENT_ID = values.Value("forms", environ_name="OIDC_RP_CLIENT_ID", environ_prefix=None)
    OIDC_RP_CLIENT_SECRET = SecretFileValue(
        None,
        environ_name="OIDC_RP_CLIENT_SECRET",
        environ_prefix=None,
    )
    OIDC_OP_JWKS_ENDPOINT = values.Value(environ_name="OIDC_OP_JWKS_ENDPOINT", environ_prefix=None)
    OIDC_OP_AUTHORIZATION_ENDPOINT = values.Value(
        environ_name="OIDC_OP_AUTHORIZATION_ENDPOINT", environ_prefix=None
    )
    OIDC_OP_TOKEN_ENDPOINT = values.Value(
        None, environ_name="OIDC_OP_TOKEN_ENDPOINT", environ_prefix=None
    )
    OIDC_OP_USER_ENDPOINT = values.Value(
        None, environ_name="OIDC_OP_USER_ENDPOINT", environ_prefix=None
    )
    OIDC_OP_LOGOUT_ENDPOINT = values.Value(
        None, environ_name="OIDC_OP_LOGOUT_ENDPOINT", environ_prefix=None
    )
    OIDC_REDIRECT_FIELD_NAME = values.Value(
        "returnTo", environ_name="OIDC_REDIRECT_FIELD_NAME", environ_prefix=None
    )
    OIDC_AUTH_REQUEST_EXTRA_PARAMS = values.DictValue(
        {}, environ_name="OIDC_AUTH_REQUEST_EXTRA_PARAMS", environ_prefix=None
    )
    OIDC_RP_SCOPES = values.Value(
        "openid email", environ_name="OIDC_RP_SCOPES", environ_prefix=None
    )
    LOGIN_REDIRECT_URL = values.Value(None, environ_name="LOGIN_REDIRECT_URL", environ_prefix=None)
    LOGIN_REDIRECT_URL_FAILURE = values.Value(
        None, environ_name="LOGIN_REDIRECT_URL_FAILURE", environ_prefix=None
    )
    LOGOUT_REDIRECT_URL = values.Value(
        None, environ_name="LOGOUT_REDIRECT_URL", environ_prefix=None
    )
    OIDC_USE_NONCE = values.BooleanValue(
        default=True, environ_name="OIDC_USE_NONCE", environ_prefix=None
    )
    OIDC_REDIRECT_REQUIRE_HTTPS = values.BooleanValue(
        default=False, environ_name="OIDC_REDIRECT_REQUIRE_HTTPS", environ_prefix=None
    )
    OIDC_REDIRECT_ALLOWED_HOSTS = values.ListValue(
        default=[], environ_name="OIDC_REDIRECT_ALLOWED_HOSTS", environ_prefix=None
    )
    OIDC_STORE_ID_TOKEN = values.BooleanValue(
        default=True, environ_name="OIDC_STORE_ID_TOKEN", environ_prefix=None
    )
    OIDC_USE_PKCE = values.BooleanValue(
        default=False, environ_name="OIDC_USE_PKCE", environ_prefix=None
    )
    OIDC_PKCE_CODE_CHALLENGE_METHOD = values.Value(
        default="S256",
        environ_name="OIDC_PKCE_CODE_CHALLENGE_METHOD",
        environ_prefix=None,
    )
    OIDC_PKCE_CODE_VERIFIER_SIZE = values.IntegerValue(
        default=64, environ_name="OIDC_PKCE_CODE_VERIFIER_SIZE", environ_prefix=None
    )
    OIDC_FALLBACK_TO_EMAIL_FOR_IDENTIFICATION = values.BooleanValue(
        default=True,
        environ_name="OIDC_FALLBACK_TO_EMAIL_FOR_IDENTIFICATION",
        environ_prefix=None,
    )

    OIDC_STORE_ACCESS_TOKEN = values.BooleanValue(
        default=False, environ_name="OIDC_STORE_ACCESS_TOKEN", environ_prefix=None
    )
    OIDC_STORE_REFRESH_TOKEN = values.BooleanValue(
        default=False, environ_name="OIDC_STORE_REFRESH_TOKEN", environ_prefix=None
    )
    OIDC_STORE_REFRESH_TOKEN_KEY = values.Value(
        default=None,
        environ_name="OIDC_STORE_REFRESH_TOKEN_KEY",
        environ_prefix=None,
    )

    # OIDC claims to store
    OIDC_STORE_CLAIMS = values.ListValue(
        default=[],
        environ_name="OIDC_STORE_CLAIMS",
        environ_prefix=None,
    )

    # WARNING: Enabling this setting allows multiple user accounts to share the same email
    # address. This may cause security issues and is not recommended for production use when
    # email is activated as fallback for identification (see previous setting).
    OIDC_ALLOW_DUPLICATE_EMAILS = values.BooleanValue(
        default=False,
        environ_name="OIDC_ALLOW_DUPLICATE_EMAILS",
        environ_prefix=None,
    )

    OIDC_USER_INFO = values.ListValue(
        default=[],
        environ_name="OIDC_USER_INFO",
        environ_prefix=None,
    )

    OIDC_USERINFO_FULLNAME_FIELDS = values.ListValue(
        default=["first_name", "last_name"],
        environ_name="OIDC_USERINFO_FULLNAME_FIELDS",
        environ_prefix=None,
    )
    OIDC_USERINFO_SHORTNAME_FIELD = values.Value(
        default="first_name",
        environ_name="OIDC_USERINFO_SHORTNAME_FIELD",
        environ_prefix=None,
    )

    ALLOW_LOGOUT_GET_METHOD = values.BooleanValue(
        default=True, environ_name="ALLOW_LOGOUT_GET_METHOD", environ_prefix=None
    )

    # Logging
    # We want to make it easy to log to console but by default we log production
    # to Sentry and don't want to log to console.
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "simple": {
                "format": "{asctime} {name} {levelname} {message}",
                "style": "{",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "simple",
            },
        },
        # Override root logger to send it to console
        "root": {
            "handlers": ["console"],
            "level": values.Value(
                "INFO", environ_name="LOGGING_LEVEL_LOGGERS_ROOT", environ_prefix=None
            ),
        },
        "loggers": {
            "core": {
                "handlers": ["console"],
                "level": values.Value(
                    "INFO",
                    environ_name="LOGGING_LEVEL_LOGGERS_APP",
                    environ_prefix=None,
                ),
                "propagate": True,
            },
        },
    }

    # pylint: disable=invalid-name
    @property
    def ENVIRONMENT(self):
        """Environment in which the application is launched."""
        return self.__class__.__name__.lower()

    # pylint: disable=invalid-name
    @property
    def RELEASE(self):
        """
        Return the release information.

        Delegate to the module function to enable easier testing.
        """
        return get_release()

    @classmethod
    def post_setup(cls):
        """Post setup configuration.
        This is the place where you can configure settings that require other
        settings to be loaded.
        """
        super().post_setup()

        # The SENTRY_DSN setting should be available to activate sentry for an environment
        if cls.SENTRY_DSN is not None:
            sentry_sdk.init(
                dsn=cls.SENTRY_DSN,
                environment=cls.__name__.lower(),
                release=get_release(),
                integrations=[DjangoIntegration()],
                before_send=scrub_event,
                max_request_body_size="never",
            )
            sentry_sdk.set_tag("application", "backend")

        if cls.OIDC_FALLBACK_TO_EMAIL_FOR_IDENTIFICATION and cls.OIDC_ALLOW_DUPLICATE_EMAILS:
            raise ValueError(
                "Both OIDC_FALLBACK_TO_EMAIL_FOR_IDENTIFICATION and "
                "OIDC_ALLOW_DUPLICATE_EMAILS cannot be set to True simultaneously. "
            )

        if cls.DRIVE_AUTH_MODE not in ("direct", "fake"):
            raise ValueError("DRIVE_AUTH_MODE must be one of: direct, fake.")
        if cls.DRIVE_AUTH_MODE == "fake" and issubclass(cls, Production):
            raise ValueError("DRIVE_AUTH_MODE=fake is for development and tests only.")

        if cls.POSTHOG_KEY is not None:
            posthog.api_key = cls.POSTHOG_KEY
            posthog.host = cls.POSTHOG_HOST


class Build(Base):
    """Settings used when the application is built.

    This environment should not be used to run the application. Just to build it with non-blocking
    settings.
    """

    SESSION_CACHE_ALIAS = "default"
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    }
    SECRET_KEY = values.Value("DummyKey")
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": values.Value(
                "whitenoise.storage.CompressedManifestStaticFilesStorage",
                environ_name="STORAGES_STATICFILES_BACKEND",
            ),
        },
    }


class Development(Base):
    """
    Development environment settings

    We set DEBUG to True and configure the server to respond from all hosts.
    """

    ALLOWED_HOSTS = ["*"]
    CORS_ALLOW_ALL_ORIGINS = True
    CSRF_TRUSTED_ORIGINS = [
        "http://localhost:8700",
        "http://localhost:8701",
        *values.ListValue([], environ_name="CSRF_TRUSTED_ORIGINS"),
    ]
    DEBUG = True
    LOAD_E2E_URLS = True

    SESSION_COOKIE_NAME = "forms_sessionid"

    USE_SWAGGER = True

    DEBUG_TOOLBAR_CONFIG = {
        "SHOW_TOOLBAR_CALLBACK": lambda request: True,
    }

    def __init__(self):
        # pylint: disable=invalid-name
        self.MIDDLEWARE += ["debug_toolbar.middleware.DebugToolbarMiddleware"]
        # pylint: disable=invalid-name
        self.INSTALLED_APPS += [
            "django_extensions",
            "drf_spectacular_sidecar",
            "debug_toolbar",
            "e2e",
            "demo",
        ]


class Test(Base):
    """Test environment settings"""

    SESSION_CACHE_ALIAS = "default"
    CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
    }

    PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ]
    USE_SWAGGER = True

    CELERY_TASK_ALWAYS_EAGER = values.BooleanValue(True)

    DRIVE_AUTH_MODE = "fake"

    OIDC_STORE_ACCESS_TOKEN = False
    OIDC_STORE_REFRESH_TOKEN = False

    def __init__(self):
        # pylint: disable=invalid-name
        self.INSTALLED_APPS += ["drf_spectacular_sidecar", "e2e", "demo"]


class ContinuousIntegration(Test):
    """
    Continuous Integration environment settings

    nota bene: it should inherit from the Test environment.
    """


class Production(Base):
    """
    Production environment settings

    You must define the ALLOWED_HOSTS environment variable in Production
    configuration (and derived configurations):
    ALLOWED_HOSTS=["foo.com", "foo.fr"]
    """

    # Security
    # Add allowed host from environment variables.
    # The machine hostname is added by default,
    # it makes the application pingable by a load balancer on the same machine by example
    ALLOWED_HOSTS = [
        *values.ListValue([], environ_name="ALLOWED_HOSTS"),
        gethostbyname(gethostname()),
    ]
    CSRF_TRUSTED_ORIGINS = values.ListValue([])
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True

    # SECURE_PROXY_SSL_HEADER allows to fix the scheme in Django's HttpRequest
    # object when your application is behind a reverse proxy.
    #
    # Keep this SECURE_PROXY_SSL_HEADER configuration only if :
    # - your Django app is behind a proxy.
    # - your proxy strips the X-Forwarded-Proto header from all incoming requests
    # - Your proxy sets the X-Forwarded-Proto header and sends it to Django
    #
    # In other cases, you should comment the following line to avoid security issues.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = values.IntegerValue(
        31536000, environ_name="DJANGO_SECURE_HSTS_SECONDS", environ_prefix=None
    )
    SECURE_HSTS_PRELOAD = True
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [
        "^__lbheartbeat__",
        "^__heartbeat__",
    ]

    # Modern browsers require to have the `secure` attribute on cookies with `Samesite=none`
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True

    # Privacy
    SECURE_REFERRER_POLICY = "same-origin"


class Feature(Production):
    """
    Feature environment settings

    nota bene: it should inherit from the Production environment.
    """


class Staging(Production):
    """
    Staging environment settings

    nota bene: it should inherit from the Production environment.
    """


class PreProduction(Production):
    """
    Pre-production environment settings

    nota bene: it should inherit from the Production environment.
    """
