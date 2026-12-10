# 02 — Architecture & project setup

Forms is a **structural clone of Drive** with Drive-specific parts removed (WOPI, ltree, SDK relay,
ds-proxy, mimetype allow-lists, column preferences). Anything not stated here: *do what Drive does*.

## 1. System overview

```mermaid
flowchart LR
    Author((Author)) -- HTTPS --> FE["Frontend<br/>Next.js static export<br/>(nginx)"]
    Respondent((Respondent)) -- HTTPS --> FE
    FE -- "REST /api/v1.0" --> BE["Backend<br/>Django + DRF"]
    BE -- OIDC --> IDP["Keycloak / ProConnect"]
    BE --> PG[(PostgreSQL)]
    BE --> REDIS[(Redis<br/>cache, sessions, broker)]
    BE --> S3[(S3 / Garage<br/>uploaded answer files)]
    BE -- enqueue --> CEL["Celery workers<br/>emails · drive sync · exports · purge"]
    CEL --> SMTP[[SMTP]]
    CEL -- "token exchange (RFC 8693)" --> MEN["Menshen"]
    CEL -- "external_api/v1.0 (Bearer, resource server)" --> DRIVE["La Suite Drive"]
    CEL -. P3 .-> FIND["Find (search)"]
    BE -. P3 .-> DC["DeployCenter (entitlements)"]
```

## 2. Repository layout

New git repo `forms/` (this folder), mirroring Drive:

```
forms/
├── README.md  CHANGELOG.md  CONTRIBUTING.md  SECURITY.md  LICENSE (MIT)  UPGRADE.md
├── Makefile  Dockerfile  compose.yaml  renovate.json  .gitlint  gitlint/  crowdin/
├── bin/                     # pytest, pylint, manage, compose, fernetkey, update_openapi_schema
├── env.d/development/       # common, common.local, postgresql, kc_postgresql, crowdin …
├── docker/                  # nginx dev conf, keycloak realm.json (realm "forms" + client "forms")
├── docs/                    # env.md, installation/, architecture.md, drive-integration.md, plan/ (this)
└── src/
    ├── backend/
    │   ├── pyproject.toml  uv.lock  manage.py
    │   ├── forms_project/   # Django project package (settings, urls, wsgi, celery_app, configuration/theme/default.json)
    │   ├── core/            # users, forms, questions, responses, accesses, invitations, notifications, drive sync
    │   │   ├── api/         # viewsets.py, serializers.py, permissions.py, filters.py, throttling.py
    │   │   ├── questions/   # type registry: pydantic config schemas, answer validators, exporters, aggregators
    │   │   ├── services/    # drive_client.py, spreadsheet.py, notifications.py, search_indexers.py (P3)
    │   │   ├── tasks/       # mail.py, drive_sync.py, exports.py, purge.py
    │   │   ├── templates/mail/{html,text}/   # built from src/mail
    │   │   ├── factories.py  models.py  admin.py  signals.py  malware_detection.py
    │   │   └── tests/
    │   ├── demo/            # create_demo command (forms with realistic responses)
    │   ├── e2e/             # user-auth viewset for Playwright
    │   └── locale/
    ├── frontend/
    │   ├── package.json     # yarn 1 workspaces: apps/*, packages/*
    │   ├── Dockerfile
    │   └── apps/
    │       ├── forms/       # Next.js app
    │       └── e2e/         # Playwright
    ├── mail/                # MJML sources → backend templates
    └── helm/forms/          # chart cloned from drive/src/helm/drive
```

> **Naming note:** the Django project package is `forms_project` rather than `forms` to avoid any
> confusion with `django.forms` and with apps' conventional `forms.py` modules. The ruff isort
> section is `forms = ["core"]`; DB tables are prefixed `forms_*`; Celery app name `forms`.

## 3. Backend stack (pinned like Drive 0.18)

- Python 3.13, uv (`uv_build`), Django 5.2.x, `django-configurations` (Base/Build/Development/Test/
  ContinuousIntegration/Production/Feature/Staging/PreProduction).
- DRF 3.17, `drf-spectacular` (+ sidecar), `drf-standardized-errors`, `django-filter`.
- `django-lasuite[all]` (OIDC login & resource-server client, malware detection, monitored throttles,
  role choices, `SecretFileValue`).
- `mozilla-django-oidc`, `django-redis`, `celery[redis]`, `django-storages[s3]`, `boto3`,
  `psycopg[binary]`, `dj-database-url`, `dockerflow`, `whitenoise`, `gunicorn`, `sentry-sdk`,
  `posthog`, `django-cors-headers`, `django-timezone-field`, `pydantic`, `django-pydantic-field`.
- **New for Forms**: `openpyxl` (XLSX), `odfpy` or `pyexcel-ods3` (ODS), `django-fernet-encrypted-fields`
  (already used by Calendars; stores Drive refresh tokens), `qrcode` (P2), `bleach`/`nh3` (sanitising
  author-provided rich text, P2), `weasyprint` (PDF of forms/responses, P2 — Drive's image already
  ships cairo/pango), `icalendar` (`.ics` for registration forms, P2), `menshen_client` (token exchange).
- **Dropped vs Drive**: `django-ltree`, `easy_thumbnails`, `zipstream-ng` (until P2 zip of uploads),
  `wopi` app, `djangorestframework-api-key` (until metrics P3).

### Settings specific to Forms (in addition to Drive's)
| Env var | Default | Purpose |
|---|---|---|
| `FORMS_PUBLIC_BASE_URL` | `EMAIL_URL_APP` | Base for respond links `/f/{slug}` |
| `FORMS_MAX_QUESTIONS` | 300 | Hard cap per form |
| `FORMS_MAX_RESPONSES_PER_FORM` | 100000 | Safety cap |
| `FORMS_ALLOW_PUBLIC_RESPONSES` | True | Operator can forbid `response_reach=public` |
| `FORMS_RESPONDENT_RECEIPT_MODE` | `verified_only` | `verified_only` \| `any` (see 08-security) |
| `FORMS_CAPTCHA_BACKEND` | `none` | `none` \| `altcha` (self-hosted PoW) (P2) |
| `FORMS_RESPONSE_FILE_MAX_SIZE` | 10 MB | Per uploaded answer file |
| `DRIVE_INTEGRATION_ENABLED` | False | Turns the Drive sheet feature on |
| `DRIVE_API_URL` | — | e.g. `https://drive.example/external_api/v1.0` |
| `DRIVE_APP_URL` | — | For "Open in Drive" links |
| `DRIVE_SYNC_DEBOUNCE_SECONDS` | 30 | Coalesce bursts of submissions |
| `DRIVE_TOKEN_ENCRYPTION_KEY` | — | Fernet key for stored refresh tokens (`bin/fernetkey`) |
| `NOTIFICATION_DIGEST_HOUR` | 8 | Daily digest send hour (P2) |
| `THROTTLE_RESPONSE_SUBMIT` | `30/minute` (per IP) | Respondent submission throttle |
| `THROTTLE_RESPONSE_SUBMIT_FORM` | `600/minute` (per form) | Global per-form cap |

## 4. Frontend stack

Same as Drive (Next 15 pages router, `output: "export"`, React 19, TS strict, `@/*` alias,
TanStack Query 5, react-hook-form, i18next, react-toastify via ui-kit toasts, posthog-js), **except**:

- UI: `@gouvfr-lasuite/ui-components@^1.5` + `@gouvfr-lasuite/ui-tokens@^3.2` (not the legacy
  `ui-kit` + `cunningham-react` pair). Import `/style`, `/fonts/marianne`, `/fonts/material-icons`
  once in `globals.scss`; one `CunninghamProvider`.
- Add `@dnd-kit/sortable` (explicitly declared — Drive relies on transitive deps, we won't).
- Theme: `apps/forms/cunningham.ts` deep-merges `cunninghamConfig` with Forms component tokens
  (logo, favicon, gaufre). Themes: **`default`** (La Suite theme, Hanken Grotesk — shipped default) and `dark`; `dsfr-*`/`anct-*` only when an
  operator sets `FRONTEND_THEME` (French State deployments; DSFR + Marianne are reserved for State services).
  Unlike Drive, the fallback when `FRONTEND_THEME` is unset is `default`, not `dsfr-light`.
- Feature folders (`src/features/…`): `api`, `auth`, `config`, `layouts`, `forms-explorer`,
  `editor`, `questions` (type registry), `respond`, `responses`, `share`, `drive`, `notifications`,
  `i18n`, `analytics`, `ui`.
- Drivers pattern kept (`features/drivers/Driver.ts` + `StandardDriver`), so a mock driver can back
  Storybook-like dev and unit tests.
- The respondent page must stay light: **no PostHog, no Gaufre, no UserMenu when anonymous**,
  lazy-load the editor bundle only on `/forms/*`.
- **Lazy-load question type components** on the respond page: only bundle the types present in
  the form's schema (never all P1 types at once). This keeps the JS payload under the 150 KB gz
  budget even for complex forms with many different question types.

### Routes (pages router, static export)
| Route | Page | Auth |
|---|---|---|
| `/` | Home/hero (redirects logged-in users to `/forms`) | public |
| `/forms` · `/forms/shared` · `/forms/recent` · `/forms/favorites` · `/forms/trash` | Explorer lists | login |
| `/forms/[id]/edit` | Editor (tab Questions) | login |
| `/forms/[id]/responses` | Responses (Summary / Table / Individual sub-tabs) | login |
| `/forms/[id]/settings` | Settings | login |
| `/forms/[id]/preview` | Preview of draft | login |
| `/f/[slug]` | **Respond page** | depends on `response_reach` |
| `/f/[slug]/done` | Confirmation | — |
| `/f/[slug]/edit/[token]` | Edit my response (P2) | token |
| `/401`, `/403`, `/404` | Errors | — |

nginx `try_files` regexes map each dynamic route to its exported `[id].html` (Drive pattern).
A generated `nginx.conf` template (derived from the pages directory in CI) is version-controlled
and tested to catch mapping errors before merge. With 15+ dynamic route patterns, the static
export nginx mapping is fragile and must be tested end-to-end.
`/f/*` pages are served with `X-Frame-Options` **removed** and `Content-Security-Policy:
frame-ancestors *` (configurable) so forms are embeddable; everything else keeps `DENY`.

## 5. Local development

`compose.yaml` services: `postgresql`, `redis`, `mailcatcher`, `garage`
(single node, creates the `forms-media-storage` bucket), `app-dev`, `celery-dev`, `celery-beat-dev` (digests, purge), `nginx`,
`frontend-dev`, `keycloak` + `kc_postgresql`, `crowdin`, `node`. All on the external
`lasuite-network` so `app-dev` can reach Drive's `app-dev`/nginx.

Port block **87xx** (unused by drive 30xx/80xx, calendars 893x, hub 98xx, find 100xx):

| Service | Host port |
|---|---|
| frontend-dev | 8700 |
| app-dev (Django) | 8701 |
| nginx (keycloak + media) | 8702 |
| mailcatcher UI | 8703 |
| postgresql | 8704 |
| redis | 8705 |
| garage S3 API | 8706 |

**Drive integration in dev:** a resource server only accepts tokens issued by the IdP it
introspects. Two profiles:
- `make run` — Forms with its own Keycloak realm, Drive integration off.
- `make run-with-drive` — `env.d/development/common.drive` points Forms' OIDC at **Drive's Keycloak
  realm** (`localhost:8083/realms/drive`), with a new client `forms` added to Drive's `realm.json`
  (scope `offline_access` allowed) and `OIDC_RS_ALLOWED_AUDIENCES=forms` set on Drive.

Makefile: same targets as Drive (`bootstrap`, `run`, `stop`, `down`, `migrate`, `makemigrations`,
`superuser`, `demo`, `lint`, `test`, `test-back-parallel`, `mails-build`, `i18n-*`, `crowdin-*`,
`frontend-*`, `run-tests-e2e`, `build-k8s-cluster`, `start-tilt`) + `run-with-drive`.

## 6. Production / Helm (from Milestone 0 — details in [11](11-kubernetes-helm.md))

Clone `drive/src/helm/drive` → `src/helm/forms`, rename, then:
- keep: backend deployment/svc, celery worker, **celery beat** (enable by default: digests, purge,
  retention, drive-sync safety net), migrate & createsuperuser jobs, frontend, ingress, ingressAdmin,
  ingressMedia (for answer files), posthog ingresses, theme customization ConfigMap.
- drop: configureWopi job, media preview ingress.
- add: second ingress rule for `/f/` with relaxed frame headers (or annotation on the frontend ingress).
- images: `lasuite/forms-backend`, `lasuite/forms-frontend`.

## 7. Quality gates & CI (copy Drive workflows)
- `.github/workflows/forms.yml`: `lint-git` (gitlint emoji), `check-changelog`, `lint-changelog`,
  spellcheck, `lint-back` (ruff format/check, pylint), `test-back` (pytest -n auto, Postgres + Redis
  services), `build-mails`.
- `forms-frontend.yml`: lint, `tsc --noEmit`, jest, build, Playwright e2e (chromium/firefox/webkit).
- `docker-hub.yml`, `release-helm-chart.yaml`, `helmfile-linter.yaml`, crowdin upload/download.
- OpenAPI schema test (`core/tests/swagger/test_openapi_schema.py`) + `bin/update_openapi_schema`;
  frontend types generated from it (P2) to avoid DTO drift.
- Accessibility: `@axe-core/playwright` checks on the respond page in CI (RGAA is a legal
  requirement for French public services).
- Conventions: Keep-a-Changelog with gitmoji entries `✨(backend) …`, commits `<gitmoji>(<scope>) subject`.
