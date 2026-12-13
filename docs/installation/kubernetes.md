# Installation on a Kubernetes cluster

Operator guide for the `forms` Helm chart (`src/helm/forms`). Forms is a third-party proposal for
La Suite, not an official La Suite project: the container images and the chart are published by
this repository only. All hosts below use `example.org`.

## Prerequisites

- Kubernetes with an ingress controller (the examples use ingress-nginx) and TLS (e.g. cert-manager)
- PostgreSQL 16 or later (database, user and password for Forms)
- Redis (cache, sessions, throttles and the Celery broker)
- An S3 compatible bucket (response exports and, in development, the fake Drive files)
- An SMTP server (invitations, notifications, export-ready mails: all sent by Celery workers)
- An OIDC provider (Keycloak, ProConnect-like proxies, ...)
- Optional: a Drive instance for the live responses spreadsheet

## Images

`ghcr.io/wqrld/forms-backend` (gunicorn on 8000) and `ghcr.io/wqrld/forms-frontend` (nginx on 8080)
are built by `.github/workflows/images.yml`, tagged with the commit sha, the branch and the
semver tag. GHCR packages are **private by default**: either make both packages public
(GitHub, Packages, Package settings, Change visibility) or create a pull secret and reference it:

```
kubectl -n forms create secret docker-registry ghcr-pull-secret \
  --docker-server=ghcr.io --docker-username=<user> --docker-password=<token with read:packages>
# values: image.credentials.name: ghcr-pull-secret
```

Pin `image.tag` and `frontend.image.tag` to a release tag instead of `latest`. Both images run as
user `1001:127`; the chart runs them with `runAsNonRoot`, no capabilities and a **read-only root
filesystem** (an emptyDir is mounted on `/tmp`).

## Secrets and configuration

Every setting is an environment variable (`backend.envVars`, shared by the web pods, workers, beat
and jobs). A value is either a string or a `secretKeyRef` / `configMapKeyRef`. Create a secret:

```
kubectl create namespace forms
kubectl -n forms create secret generic forms-backend \
  --from-literal=DJANGO_SECRET_KEY="$(openssl rand -base64 50)" \
  --from-literal=DB_PASSWORD=... \
  --from-literal=AWS_S3_ACCESS_KEY_ID=... --from-literal=AWS_S3_SECRET_ACCESS_KEY=... \
  --from-literal=OIDC_RP_CLIENT_SECRET=... \
  --from-literal=DJANGO_EMAIL_HOST_PASSWORD=...
```

Variables a deployment **must** set (see `src/helm/values.example.yaml` for a complete file):

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | secret; also derives the Drive token key if none is given |
| `DJANGO_ALLOWED_HOSTS` | your host(s), e.g. `forms.example.org` (the pod IP is added automatically for probes) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://forms.example.org` |
| `DJANGO_NUM_PROXIES` | number of reverse proxies in front of Django (chart default `1`); per-IP throttles of the public respond endpoint rely on it |
| `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PORT`, `DB_PASSWORD` | PostgreSQL |
| `REDIS_URL`, `DJANGO_CELERY_BROKER_URL` | Redis (cache/sessions/throttles, Celery broker) |
| `AWS_S3_ENDPOINT_URL`, `AWS_S3_REGION_NAME`, `AWS_STORAGE_BUCKET_NAME`, `AWS_S3_ACCESS_KEY_ID`, `AWS_S3_SECRET_ACCESS_KEY` | S3 |
| `OIDC_OP_JWKS_ENDPOINT`, `OIDC_OP_AUTHORIZATION_ENDPOINT`, `OIDC_OP_TOKEN_ENDPOINT`, `OIDC_OP_USER_ENDPOINT`, `OIDC_OP_LOGOUT_ENDPOINT`, `OIDC_RP_CLIENT_ID`, `OIDC_RP_CLIENT_SECRET`, `OIDC_RP_SCOPES` | sign in |
| `OIDC_REDIRECT_ALLOWED_HOSTS`, `LOGIN_REDIRECT_URL`, `LOGIN_REDIRECT_URL_FAILURE`, `LOGOUT_REDIRECT_URL` | where users land |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD`, `DJANGO_EMAIL_USE_TLS`, `DJANGO_EMAIL_FROM`, `DJANGO_EMAIL_URL_APP` | mail (links in mails use `EMAIL_URL_APP`) |

Useful optional ones: `SENTRY_DSN`, `FRONTEND_THEME` (`default` unless you run a State service),
`FRONTEND_HIDE_GAUFRE`, `THEME_CUSTOMIZATION_FILE_PATH`, `NOTIFY_BURST_THRESHOLD`, `NOTIFICATION_DIGEST_HOUR`,
`FORMS_RESPONDENT_RECEIPT_MODE`, `FORMS_EXPORT_ASYNC_THRESHOLD`, `FORMS_MAX_RESPONSES_PER_FORM`,
`THROTTLE_RESPONSE_SUBMIT`, `THROTTLE_RESPONSE_SUBMIT_FORM` (see `forms_project/settings.py`).
Settings declared without an explicit name carry the `DJANGO_` prefix (`DJANGO_EMAIL_*`,
`DJANGO_CELERY_BROKER_URL`, `DJANGO_LANGUAGE_CODE`); the others (`DB_*`, `OIDC_*`, `AWS_*`,
`FORMS_*`, `DRIVE_*`...) are read as written. The Production configuration refuses
`DRIVE_AUTH_MODE=fake`.

## App switcher (La Gaufre)

The Gaufre is hidden unless you configure it: nothing third-party is loaded by default. Enable
`backend.themeCustomization` in the Helm values and put a `waffle` key in the JSON
(`LaGaufreV2Props`, same as Docs): either a dynamic source,

```json
{ "waffle": { "apiUrl": "https://services.example.org/api/services", "widgetPath": "https://services.example.org/lagaufre.js" } }
```

or a static list:

```json
{ "waffle": { "data": { "services": [{ "name": "Docs", "url": "https://docs.example.org", "maturity": "stable" }] } } }
```

`FRONTEND_HIDE_GAUFRE=true` hides it regardless.

## Identity provider

Create a confidential OIDC client (`OIDC_RP_CLIENT_ID`, `OIDC_RP_CLIENT_SECRET`) with the
authorization code flow (PKCE is supported) and these redirect URIs:

- `https://forms.example.org/api/v1.0/callback/` (sign in)
- `https://forms.example.org/api/v1.0/drive/callback/` (only for the Drive integration)

Post-logout redirect: `https://forms.example.org`. The IdP must be allowed to issue **offline
tokens** (`offline_access` scope) for the Drive integration, and must expose an `email` claim.

## Installing

```
helm install forms src/helm/forms -n forms -f my-values.yaml
helm upgrade forms src/helm/forms -n forms -f my-values.yaml
```

Start from `src/helm/values.example.yaml`. The chart renders:

| Workload | Notes |
|---|---|
| `forms-backend` | gunicorn, 3 replicas, liveness `/__lbheartbeat__`, readiness `/__heartbeat__` (the only paths exempt from the HTTPS redirect) |
| `forms-backend-celery-default` | `celery worker -Q celery,mail`: mails use the `mail` queue, everything else the default `celery` queue; **a worker must consume both** |
| `forms-backend-celery-beat` | **exactly one replica** (`Recreate`); never scale it |
| `forms-frontend` | nginx serving the static export |
| `forms-backend-migrate` | `manage.py migrate` as a Helm `pre-install,pre-upgrade` hook |
| `forms-backend-createsuperuser` | optional (`backend.createsuperuser.enabled`), `DJANGO_SUPERUSER_EMAIL`/`DJANGO_SUPERUSER_PASSWORD` style bootstrap, post-install hook |

Without Helm hooks (Argo CD, `helmfile template`) set `backend.migrateJobAnnotations: {}`; the Job
is then a plain Job replaced on sync.

Beat schedules: Drive sync safety net every 15 min, daily digests (a run each hour, mailing the
users for whom it is `NOTIFICATION_DIGEST_HOUR` local time), expired exports purge each hour.
Add a dedicated worker pool in `backend.celeryWorkers` only when tasks are routed to its queue
(`DJANGO_CELERY_TASK_ROUTES`).

Off by default: `networkPolicy` (frontend/backend accept the ingress controller only; list
`networkPolicy.backend.egress` rules to restrict egress), `backend.autoscaling` and
`frontend.autoscaling` (HPA; beat is never scaled), `serviceMonitor` (the backend does not expose
`/metrics` yet). PodDisruptionBudgets are on.

## Ingress and headers

`ingress` routes `/` to the frontend and `/api` to the backend; `ingressAdmin` exposes `/admin`
(+ `/static` for its assets), typically restricted by IP with
`nginx.ingress.kubernetes.io/whitelist-source-range`. `ingressRespond` is optional: use it for
controller level rate limits on `/f` (`nginx.ingress.kubernetes.io/limit-rps`) and/or a host of its
own for public links (`ingressRespond.host: f.example.org`).

**Do not set header annotations** (`configuration-snippet`, `more_set_headers`,
`add_header`...) on any of these ingresses. The frontend nginx owns the framing policy:
`X-Frame-Options: DENY` and `frame-ancestors 'none'` everywhere except `/f/`, which is embeddable
(`frame-ancestors *`) and carries `X-Robots-Tag: noindex`. To restrict embedding to your sites,
edit `src/frontend/apps/forms/conf/default.conf` and rebuild the frontend image. Django adds HSTS
and the other security headers for API responses.

## Drive integration (optional)

Needs a Drive that exposes the upstream `PUT items/{id}/content/` action. Set on the backend:

```
DRIVE_INTEGRATION_ENABLED: "True"
DRIVE_AUTH_MODE: direct
DRIVE_API_URL: https://drive.example.org/api/v1.0
DRIVE_APP_URL: https://drive.example.org
DRIVE_TOKEN_ENCRYPTION_KEY: <secretKeyRef, Fernet key: bin/fernetkey>
DRIVE_OIDC_EXTRA_SCOPES: <scope the IdP needs for a Forms token to call Drive, if any>
```

or keep `DRIVE_INTEGRATION_ENABLED=False` (default). Add the `.../api/v1.0/drive/callback/`
redirect URI to the IdP client. Syncs are debounced (`DRIVE_SYNC_DEBOUNCE_SECONDS`, 30 s) and
paused after `DRIVE_SYNC_MAX_FAILURES` failures. A Menshen token exchange (doc 06 §3) is not wired
in the chart yet.

## Local cluster (kind + Tilt)

```
make build-k8s-cluster   # bin/start-kind.sh: kind, registry localhost:5001, ingress-nginx, mkcert, namespace forms
make start-tilt          # bin/Tiltfile: builds the images, helmfile -n forms -e dev template, live sync
make helm-lint           # helmfile -e dev lint
make helm-readme         # regenerate src/helm/forms/README.md from values.yaml
```

Requires docker, kind, kubectl, mkcert, helm, helmfile and tilt. Hosts are
`forms.127.0.0.1.nip.io` (app), `forms-keycloak.127.0.0.1.nip.io` (Keycloak, realm and client
`forms`, user `forms`/`forms`), `forms-s3.127.0.0.1.nip.io`. The dev values
(`src/helm/env.d/dev/values.forms.yaml.gotmpl`) use the `Feature` configuration, the fake Drive and a
writable root filesystem for live sync.

## Validating the chart without a cluster

```
docker run --rm -v "$PWD":/work -w /work alpine/helm:3 lint src/helm/forms -f src/helm/values.example.yaml
docker run --rm -v "$PWD":/work -w /work alpine/helm:3 template forms src/helm/forms -f src/helm/forms/ci/all-enabled-values.yaml \
  | docker run --rm -i ghcr.io/yannh/kubeconform:latest -strict -summary -ignore-missing-schemas
```

CI (`.github/workflows/helm.yml`) runs the same plus `helmfile lint` and a README freshness check.
