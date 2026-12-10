# 06 — Live responses spreadsheet in Drive

Requirement: **responses are written to a spreadsheet file that is visible (and openable) in Drive.**

## 1. What the user sees

1. In **Responses**, a card says *"Send responses to a spreadsheet in Drive"* → **Create spreadsheet**.
2. First time only: *"Allow Forms to update files in your Drive"* → redirect to the identity provider's
   consent screen (`offline_access`), back to Forms.
3. Choose destination: default **My files › Forms** (folder auto-created), or **Choose a folder…**
   (Drive SDK picker), and format **Excel (.xlsx)** (default) or **OpenDocument (.ods)**.
4. File `"{Form title} (responses).xlsx"` appears in Drive. The card now shows:
   `● Synced 1 min ago · Open in Drive ↗ · ⋯ (Sync now · Unlink)`.
5. Each new/edited/deleted response, and each **Publish** that changes questions, is reflected in
   the file within `DRIVE_SYNC_DEBOUNCE_SECONDS` (≈30 s) + processing time.
6. If something breaks (token revoked, file deleted/moved to trash, file open & locked in the
   editor for a long time), the card turns orange/red with an explanation and a fix action, and
   the link owner gets one email (`drive_sync_failed`).

**Semantics: one-way, Forms is the source of truth.** The *Responses* sheet is fully rewritten on
every sync. The workbook carries an *About* sheet and the Drive item `description` stating
"Managed by Forms — changes to the Responses sheet will be overwritten". (P2: preserve
other sheets the user adds — see §6.)

## 2. What exists in Drive today (verified in code)

- Drive is an OIDC **resource server** (`django-lasuite`, `docs/resource_server.md`), exposing
  `/external_api/v1.0/items/…` and `/users/me/` to tokens whose audience is in
  `OIDC_RS_ALLOWED_AUDIENCES`; actions are whitelisted by the `EXTERNAL_API` setting
  (default `items: create, list, retrieve, children, upload_ended`).
- **Creating** a file works: `POST items/{parent}/children/ {type:"file", filename}` → returns item
  with presigned `policy` → `PUT` bytes to S3 → `POST items/{id}/upload-ended/` (mimetype detection,
  malware analysis, entitlement `can_upload` check).
- **Replacing a file's content does NOT exist** in the external API:
  - `upload-ended` refuses items that are not in `PENDING` state (`item_upload_state_not_pending`);
  - `update`/`partial_update` only touch metadata;
  - the only content-write path is WOPI `PutFile` (`wopi/viewsets.py::_put_file_content`), which
    requires a WOPI access token and is designed for Collabora/OnlyOffice, honouring WOPI locks.

⇒ **An upstream change in Drive is required** (§4). Everything else can be built in Forms.

## 3. Authentication: acting for an offline user

Responses arrive when the owner is not logged in, so the browser session's access token (12 h
session, short-lived token) cannot be used. Options considered:

| Option | How | Pros | Cons |
|---|---|---|---|
| A. Offline refresh token, direct | "Connect Drive" OIDC flow requesting `offline_access`; store refresh token encrypted (`DriveConnection`); mint user access tokens (audience `forms`) and send them straight to Drive, which allows audience `forms` in `OIDC_RS_ALLOWED_AUDIENCES`. | No new component; works with today's Drive | Token carries the user's full scopes; every app a user connects needs adding to Drive's audience list; no central policy, throttling or audit |
| **B. Offline refresh token + Menshen token exchange (recommended)** | Same offline refresh token as A to get a **valid subject token**, then exchange it at **[Menshen](https://github.com/suitenumerique/menshen)** (La Suite's RFC 8693 token-exchange server) for a short-lived Drive-audience token with least-privilege scopes (`drive:item:create`, `drive:item:update-content`, …) | Suite-standard pattern (Menshen's own docs use "save Meet recordings to Drive" as the reference case); scopes and per-scope throttles are admin-configured in Menshen (`TokenExchangeRule`, `ScopeGrant`, `ActionScope`); exchanged tokens are recorded and revocable; Drive doesn't need to trust Forms directly | One more service to deploy; Drive must accept/introspect Menshen-issued tokens (Q10); still needs IdP offline tokens (Q1) |
| C. Drive "app grants" (service-to-service) | Drive accepts a client-credentials token from Forms + a per-file grant created while the user was online | Independent of IdP offline support | Bigger Drive change (new grant model, audit), new trust boundary |

What I verified in Menshen (`src/backend/token_exchange/`): the subject token is **introspected at the
IdP at exchange time** and must be active, and its audience must equal the calling service.
Exchanged tokens default to 5 minutes (`TokenExchangeRule.exchanged_token_duration`), and
`refresh_token` is always `None`. ⇒ Menshen does **not** remove the offline problem by itself. Forms
must still hold a refresh token so it can mint a fresh subject access token before each exchange.

**Decision:** implement **B**, and make A a config switch (`DRIVE_AUTH_MODE=menshen|direct`) for
deployments without Menshen. Keep `DriveClient` behind an interface so C can be added if an IdP
forbids offline tokens.

> **Note (v0.2):** ship M2 with `DRIVE_AUTH_MODE=direct` (option A) and defer the Menshen token
> exchange path to v0.2b. This avoids deploying Menshen as a new service in the initial release
> and keeps the critical path focused on the Drive upstream PR.

> **Development without Drive:** a third mode `DRIVE_AUTH_MODE=fake` (dev/test only, refused in
> `Production`) swaps in a `FakeDriveClient` that writes the generated workbook to the media
> storage (Garage) and returns a fake file id and "Open in Drive" URL. It exercises the whole sync
> path (debounce, status card, failure emails, unlink) without Drive or the upstream PR; backend
> tests mock the HTTP calls of the real client.

Menshen configuration for Forms (admin):
- `ServiceProvider` "forms" (audience = Forms' OIDC client id) + credentials; `ServiceProvider` "drive".
- `TokenExchangeRule` forms → drive, `exchanged_token_duration` 5 min.
- Preferably one **action scope** `action:forms-sync-responses` → grants on Drive
  `drive:item:list`, `drive:item:list-children`, `drive:item:create-children`,
  `drive:item:upload-ended`, `drive:item:update-content` (new, see §4), throttle e.g. `120/h`.
- Forms requests `scope=action:forms-sync-responses`, `audience=<drive audience>`,
  `requested_token_type=jwt`, using the `menshen_client` Python package (`src/client`).

Per-sync token flow: `refresh_token` → IdP → user access token (aud `forms`) → Menshen exchange →
Drive token (5 min, scoped) → Drive API calls. Exchanged tokens are cached until they expire;
nothing beyond the refresh token is persisted.

Token handling details (`core/services/drive_client.py`):
- `get_access_token(connection)`: return cached token if it expires in > 60 s; else refresh under a
  Redis lock `drive-token:{user_id}` (prevents rotation races between workers); persist the **new**
  refresh token if the IdP rotates it.
- `invalid_grant` → `DriveConnection.status = revoked`, all of the user's links → `paused`,
  one `drive_sync_failed` email asking to reconnect.
- Scopes requested: `openid email offline_access` (+ whatever Drive's `OIDC_RS_SCOPES` requires).
- `DELETE /drive/connection/` revokes at the IdP (`revocation_endpoint`) and deletes the row.

## 4. Upstream change proposal for Drive

> To be opened as an issue + PR on `suitenumerique/drive`. Small, self-contained, useful beyond Forms
> (any app generating reports into Drive).

**New item action `content` (replace a file's content)**

```
PUT /api/v1.0/items/{id}/content/              (and /external_api/v1.0/… when enabled)
Content-Type: <mimetype of the file>
Body: raw bytes (≤ DATA_UPLOAD_MAX_MEMORY_SIZE)
Optional header: If-Match: <etag/version returned by previous call>

200 {"id", "size", "updated_at", "version": "<s3 version id or etag>"}
409 {"code": "item_locked"}         – a WOPI lock is held (someone is editing in Collabora/OnlyOffice)
409 {"code": "item_upload_state_not_ready"}
412 {"code": "item_version_mismatch"} – If-Match given and file changed since
400 {"code": "item_mimetype_mismatch"} – detected mimetype differs from the item's
403 / 404 as usual (ability: `update`)
```

Implementation outline (mirrors `_put_file_content` in `wopi/viewsets.py`):
1. `ItemPermission` with new ability `content_update = can_update and type == FILE and upload_state == READY`.
2. If `LockService(item).get_lock()` is set → 409 `item_locked`.
3. Detect mimetype from the first 2 KB (`utils.detect_mimetype`), must equal `item.mimetype`.
4. `default_storage.save(item.file_key, ContentFile(body))` (bucket versioning — already enabled
   by `createbuckets` in dev — keeps history), update `size`, `updated_at`.
5. Trigger malware analysis (same as `upload-ended`), keep `upload_state` READY meanwhile, or set
   `ANALYZING` per Drive's security policy (to decide with maintainers).
6. Re-index for Find (`trigger_batch_file_indexer`) via existing signals.
7. Add `content` to the list of allowed `EXTERNAL_API["items"]["actions"]`; operators enable it.
8. Tests: locked file, wrong mimetype, size limit, reader vs editor, external API audience check.

Optional (P2) additions that make the integration nicer:
- Allow `description` in the external `partial_update` (to set "Managed by Forms").
- Enable `download` in the external API (needed for "preserve user sheets", §6).
- Drive SDK picker: a **folder** selection mode, if not already supported (Q2).

Menshen's action naming for Drive (`docs/la-suite.md`) has no content-replace action yet. Propose
`update-content` (→ scope `drive:item:update-content`), mirroring Docs' existing
`PATCH /documents/{id}/content/` = `update-content`, and add it to Menshen's reference table in
the same PR series.

Drive deployment configuration for Forms (mode `direct`; in `menshen` mode the allowed audience is
Drive's own, and introspection goes through Menshen — see Q10):
```
OIDC_RESOURCE_SERVER_ENABLED=True
OIDC_RS_ALLOWED_AUDIENCES=forms           # client_id of Forms in the IdP
EXTERNAL_API={"items":{"enabled":true,"actions":["list","retrieve","children","create","upload_ended","content"]},
              "users":{"enabled":true,"actions":["get_me"]}, …}
```

## 5. Sync algorithm (Forms side)

```mermaid
sequenceDiagram
    participant S as Submit / edit / delete / publish
    participant R as Redis
    participant W as Celery worker (queue "drive")
    participant D as Drive external API
    S->>R: mark dirty (DriveSpreadsheetLink.dirty_since ??= now)
    S->>W: sync_drive_sheet.apply_async(countdown=30) [only if no pending job key in Redis]
    W->>R: acquire lock drive-sync:{form_id}
    W->>W: started = now; build workbook (openpyxl write_only / odfpy)
    W->>D: PUT items/{id}/content/  (Bearer token for link.owner)
    alt 200
        W->>W: last_synced_at = now; clear dirty if dirty_since <= started else re-enqueue
    else 401
        W->>W: refresh token once, retry
    else 409 item_locked
        W->>W: retry with backoff 1, 2, 4 … 30 min (status "waiting: file open in editor")
    else 404 / 403
        W->>W: status = broken ("file deleted or access lost") → user can recreate
    else 5xx / network
        W->>W: exponential backoff; after 10 failures → paused + email
    end
```

- **Safety net**: Celery beat every 15 min syncs links with `dirty_since < now - 5 min` and not paused.
- **Creation flow** (`POST /forms/{id}/drive-spreadsheet/`, executed in a task, UI polls status):
  `GET users/me` → `GET items/` (find `main_workspace`) → `GET items/{ws}/children/?title=Forms`
  or create folder → `POST children` file → `PUT policy` with initial workbook → `upload-ended` →
  store `drive_item_id`.
- **Large forms**: if the generated file exceeds Drive's `DATA_UPLOAD_MAX_MEMORY_SIZE`, status
  `error: too_large` with a hint to use exports. Building uses streaming writers to bound memory.
- **Deleted form** (trash): sync stops, file is kept. **Restored form**: sync resumes.
- **Unlink**: row deleted; file untouched in Drive.
- **Ownership change**: if the link owner loses `drive_link_manage` on the form, the link pauses;
  another editor can "Take over" (re-link with their own DriveConnection to the same file, subject to
  Drive permissions).

**Implementation notes (2026-12-10, `core/drive/`):**
- `client.py` (`FakeDriveClient`, error classes with the `last_error` codes `drive_unavailable`,
  `drive_connection_revoked`, `drive_file_locked`, `drive_file_not_found`, `drive_file_too_large`;
  plus `drive_owner_lost_access` set by the sync), `workbook.py`, `sync.py` (debounce, lock, backoff,
  tasks `core.drive.sync.sync_drive_sheet` / `sync_dirty_drive_sheets` on the default `celery`
  queue — no separate `drive` queue, so deployments need no new worker).
- Creation is the first sync: `POST` creates the link (`syncing`, dirty) and the sync creates the
  file when `drive_item_id` is empty.
- `locked` and network errors share one backoff (1, 2, 4 … 30 min) and count towards
  `DRIVE_SYNC_MAX_FAILURES` (10) → `paused` + one `drive_sync_failed` mail. Not found → `broken`;
  too large → `paused`; revoked → every link of the user `paused`, one mail; reconnecting resumes them.
- Owner check runs in the worker without a request, so **team-based roles are not known there**
  (teams come from OIDC claims, like Drive): a link created by a team-only editor pauses with
  `drive_owner_lost_access`. To revisit when teams are resolved remotely (People).
- `drive_link_manage` requires an explicit access (the edit link alone never grants it): the file
  holds the responses.
- Tokens: `core.fields.EncryptedTextField` (Fernet, `DRIVE_TOKEN_ENCRYPTION_KEY`, derived from
  `SECRET_KEY` when unset).
- The `direct` client is implemented (`core/drive/client.py::DirectDriveClient`, token handling in
  `core/drive/tokens.py`, errors in `core/drive/errors.py`), tested with mocked HTTP. Tokens: cached
  access token reused while valid > 60 s, else refreshed at `OIDC_OP_TOKEN_ENDPOINT` under the cache
  lock `drive-token:{user_id}` (rotated refresh token persisted; `invalid_grant` → revoked). A 401
  from Drive forces one refresh and one retry. 403/404 → not found, 409 `item_locked` → locked,
  413 / `file_size_exceeded` → too large, anything else → retried.
  Verified in Drive's code: the external root `GET items/` and `GET items/{id}/children/` are
  paginated (`results`/`next`) and filter on `type` and `title` (case-insensitive *contains*, so the
  client compares the title exactly); items expose `main_workspace`; `POST children` takes
  `{type, filename}` (or `{type: "folder", title}`) and returns `policy`, a presigned S3 PUT URL signed
  with `x-amz-acl: private` (Drive's frontend also sends `Content-Type`); then `POST upload-ended/`.
- Consent flow (`core/drive/oidc.py`, `DriveConnectView` / `DriveCallbackView`): `GET /drive/connect/`
  stores `{state, return_to, code_verifier?}` in the session key `drive_connect` and redirects to
  `OIDC_OP_AUTHORIZATION_ENDPOINT` (`scope=openid offline_access $DRIVE_OIDC_EXTRA_SCOPES`,
  `prompt=consent`, S256 PKCE when `OIDC_USE_PKCE`). The redirect URI `/api/v1.0/drive/callback/`
  must be registered at the IdP for the Forms client. The callback exchanges the code, requires a
  refresh token, and checks `sub` at the userinfo endpoint against the signed-in user before storing
  anything. `DELETE /drive/connection/` revokes the refresh token at `DRIVE_OIDC_REVOCATION_ENDPOINT`
  (RFC 7009, optional, best effort).
  Failures redirect to `returnTo` with `?drive_error=<code>`, which the frontend must show:
  `access_denied` (user refused), `drive_no_offline_access` (IdP gave no refresh token: client not
  allowed `offline_access`), `drive_wrong_account` (signed in to the IdP as someone else),
  `drive_connect_failed` (anything else: bad state, IdP/network error).
  **Not verified:** `PUT items/{id}/content/` (does not exist upstream yet, implemented against §4),
  that the external API whitelist exposes `list`/`children`/`upload_ended` to a `forms` audience token
  in a real deployment, `AWS_S3_DOMAIN_REPLACE` reachability of the presigned URL from the Forms
  worker, and the exact error `code` Drive returns for an oversized upload (`file_size_exceeded` is
  raised by `upload-ended`, which also deletes the item). The OIDC `offline_access` consent flow is
  **not implemented yet**; `GET /drive/connect/` only works in `fake` mode.

## 6. Workbook layout

**Sheet "Responses"**
| # | Submitted at | Email | Q1 title | Q2 title | Grid Q [Row A] | Grid Q [Row B] | Old question (deleted) |
|---|---|---|---|---|---|---|---|
| 1 | 2026-11-08 14:03 | a@b.fr | Paris | Option 1; Option 3 | Good | Bad | … |

- Header row bold & frozen, autofilter, sensible column widths; dates as real date cells in the
  form owner's timezone; numbers as numbers.
- Column order = latest published version; questions removed in later versions appended at the end.
- Checkbox answers joined with `"; "`; "Other" as `Other: <text>`; files as file names + link to the
  response in Forms (never public S3 URLs).
- Formula-injection guard: cells starting with `= + - @ \t \r` are prefixed with `'`
  (CSV/XLSX export too — see 08-security).

**Sheet "About"**: form title, respond link, link to Forms responses page, last sync time,
"Managed by Forms" warning.

**P2 — preserve user sheets:** download the current file, replace only the *Responses* sheet,
keep any other sheets (pivot tables, charts) the user added. Requires Drive `download` in the
external API and careful handling of XLSX features openpyxl can't round-trip (pivot caches) — hence
P2 and opt-in.

## 7. Dev setup

`make run-with-drive` (see 02-architecture §5): Forms uses Drive's Keycloak realm with a new
`forms` client (offline access enabled). Both stacks are on `lasuite-network`; because both
compose projects name their services `app-dev`/`nginx`, give explicit network aliases
(`forms-backend`, and on the Drive side `drive-backend`) and set
`DRIVE_API_URL=http://drive-backend:8000/external_api/v1.0`.

## 8. Tests
- `DriveClient` unit tests with `responses` (HTTP mocks): token refresh & rotation, each error branch.
- Sync task: debounce (N submissions → 1 upload), dirty race (submission during sync → second run),
  locked → backoff, revoked → paused + 1 email.
- Workbook builder: column union across versions, grid expansion, formula escaping, timezone.
- Contract test (optional CI job): spin Drive from its image, run creation + content update end-to-end.
