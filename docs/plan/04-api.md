# 04 — REST API

Base: `/api/v1.0/` (URL path versioning, JSON only, `drf-standardized-errors`, page-number pagination
`page_size` ≤ 200). Auth: session (OIDC login) + `OIDCAuthentication`. Swagger at `/api/v1.0/swagger/`
in dev. Abilities returned on every form object (`abilities: {...}`), exactly like Drive items, so the
frontend never re-implements permission logic.

## 1. Authoring API (authenticated)

### Forms
| Method & path | Action | Ability |
|---|---|---|
| `GET /forms/?scope=mine\|shared\|recent\|favorites&title=&ordering=` | list | — |
| `POST /forms/` `{title?, template?}` | create (creator becomes owner, one default question) | auth |
| `GET /forms/{id}/` | retrieve: form + draft questions + abilities + drive link summary | `retrieve` |
| `PATCH /forms/{id}/` `{title, description, settings, theme, response_reach, opens_at, closes_at, max_responses…}` | update (requires `If-Match: <draft_revision>` → 412 on conflict, except when only the live fields `opens_at`/`closes_at`/`max_responses` are sent; they validate `closes_at > opens_at` and `1 ≤ max_responses ≤ FORMS_MAX_RESPONSES_PER_FORM`). Responses carry the computed `response_state` | `update` |
| `DELETE /forms/{id}/` | soft delete → trash | `destroy` |
| `GET /forms/trashbin/` · `POST /forms/{id}/restore/` · `DELETE /forms/{id}/hard-delete/` | trash | owner |
| `POST /forms/{id}/duplicate/` `{with_responses: false}` | duplicate (questions, settings; never accesses) | `duplicate` |
| `POST /forms/{id}/publish/` | snapshot draft → new `FormVersion`; sets status published | `publish` |
| `POST /forms/{id}/discard-changes/` | reset draft to `current_version` | `update` |
| `POST /forms/{id}/regenerate-slug/` | invalidate the respond link | `accesses_manage` |
| `PUT /forms/{id}/link-configuration/` | edit-side link reach/role: body `{link_reach, link_role}`, validated against `link_select_options` (`restricted` takes no role); 400 otherwise; never touches `response_reach` | `link_configuration` |
| `POST\|DELETE /forms/{id}/favorite/` | | `favorite` |
| `GET /forms/search/?q=` | title search (unaccent icontains) | auth |

### Questions (nested, draft)
| Method & path | Notes |
|---|---|
| `POST /forms/{id}/questions/` `{type, position?, title, …}` | insert; shifts positions |
| `PATCH /forms/{id}/questions/{qid}/` | partial update; config validated against type schema; changing `type` converts config when compatible (choice↔dropdown↔checkboxes) |
| `DELETE /forms/{id}/questions/{qid}/` | |
| `POST /forms/{id}/questions/{qid}/duplicate/` | |
| `POST /forms/{id}/questions/reorder/` `{order: [qid…]}` | single transaction |

All question writes bump `draft_revision` and return it; the client sends it back as `If-Match`.
Editor saves are debounced (≈800 ms) per question → small PATCHes; conflicts → toast "This form was
modified by X — reload" (P1), real-time co-editing in P3.

### Accesses & invitations (copied from Drive, flat: no tree/inheritance)
| Method & path | Notes | Ability |
|---|---|---|
| `GET /forms/{id}/accesses/` | owners/admins: every access with emails; readers/editors: owners and admins only, without emails; strangers: `[]` | `accesses_view` |
| `POST /forms/{id}/accesses/` `{user_id \| team, role}` | 400 if both/neither or already has an access; only owners grant `owner`; emails the user (Celery) | `accesses_manage` |
| `GET\|PATCH\|PUT\|DELETE /forms/{id}/accesses/{aid}/` | only `role` changes; the access `abilities` carry `set_role_to`; the last owner can be neither demoted nor removed | per-access `abilities` |
| `GET\|POST /forms/{id}/invitations/` | paginated, owners/admins only (others get an empty list / 404); email lower-cased, 400 `invitation_email_already_registered` if a user has it, 400 if already invited; sends the invitation email through Celery (`core.tasks.send_invitation_email`, on commit) | `accesses_manage` |
| `GET\|PATCH\|PUT\|DELETE /forms/{id}/invitations/{iid}/` | only `role` changes (email is fixed); only owners set `owner` | per-invitation `abilities` |
| `GET /users/?q=&form_id=` | throttled (`user_list_burst` 30/min, `user_list_sustained` 180/h); `q` of at least 5 chars else `[]`; with `@`: levenshtein distance ≤ 3 on the email, else trigram similarity; max `API_USERS_LIST_LIMIT` (5) results; `form_id` hides users who already have an access; returns `{id, email, full_name, short_name}` only | authenticated |
| `GET /users/me/` · `PATCH /users/{id}/` | current user · own `language` / `last_release_note_seen` | self |

Invitations convert to accesses when the invited address first signs in (`User._convert_valid_invitations`,
valid for `INVITATION_VALIDITY_DURATION`). The invitation email reuses the generic mail layout
(`mail/{html,text}/template`) with a title, message and "Open" button linking to `/forms/{id}/`;
it is skipped when `EMAIL_HOST` is not configured. Postgres extensions `pg_trgm` and
`fuzzystrmatch` are created by migration `0004`, with a trigram GIN index on `forms_user.email`.

### Responses (author side)
| Method & path | Notes | Ability |
|---|---|---|
| `GET /forms/{id}/responses/?page=&ordering=&submitted_after=&q=` | table rows: `{id, number, submitted_at, respondent_email, answers}` | `responses_list` |
| `GET /forms/{id}/responses/{rid}/` | single response incl. version schema it answered | `responses_list` |
| `DELETE /forms/{id}/responses/{rid}/` · `POST /forms/{id}/responses/delete-all/` (204, resets `response_count`/`last_response_at`) | marks drive sheet dirty | `responses_delete` |
| `GET /forms/{id}/responses/summary/` | per-question aggregates (see below) | `responses_list` |
| `GET /forms/{id}/responses/summary/{qid}/texts/?q=&page=&page_size=` | paginated text answers of one `short_text`/`long_text`/`email` question, newest first, `{id, number, submitted_at, text}`; 404 unknown question, 400 other types | `responses_list` |
| `POST /forms/{id}/exports/` `{format: csv\|xlsx\|ods}` | `200` file stream up to `FORMS_EXPORT_ASYNC_THRESHOLD` (5 000) responses; above, `202 {id, status}`: a Celery task writes the file to the default storage (`exports/<form>/<export>.<ext>`) and the requester gets the `export_ready` email | `responses_export` |
| `GET /forms/{id}/exports/{export_id}/download/` | Streams the file as an attachment (no public storage URL). Only the requester, while they keep `responses_export`; `404` for others, while pending/failed, after expiry (`FORMS_EXPORT_RETENTION_HOURS`, 24; hourly beat task deletes files + rows). Shares the `export` throttle | `responses_export` |
| `GET /forms/{id}/responses/{rid}/files/{fid}/` | media-auth style signed redirect to S3 (P2) | `responses_list` |

Summary payload:
```json
{"response_count": 132, "questions": [
  {"id": "…", "type": "single_choice", "answered": 130,
   "options": [{"id":"o1","label":"Paris","count":80}, {"id":"o2","label":"Lyon","count":44}],
   "other_count": 6},
  {"id": "…", "type": "linear_scale", "answered": 128, "histogram": {"1":3,"2":10,"3":30,"4":50,"5":35}, "mean": 3.8},
  {"id": "…", "type": "long_text", "answered": 97, "sample": ["…", "…"], "has_more": true}
]}
```

### Notifications
| Method & path | Notes |
|---|---|
| `GET /forms/{id}/notifications/me/` · `PUT …` `{mode, include_answers}` | current user's subscription |

### Drive integration
| Method & path | Notes |
|---|---|
| `GET /drive/connection/` | `{connected, status, drive_app_url}` for current user |
| `GET /drive/connect/?returnTo=` | starts OIDC re-auth with `offline_access` + `prompt=consent` → callback stores refresh token → redirect |
| `GET /drive/callback/?code=&state=` | OIDC redirect URI of the consent: checks the state and that the tokens belong to the signed-in user (`sub`), stores them, resumes paused links, redirects to `returnTo` (with `drive_error=<code>` on failure) |
| `DELETE /drive/connection/` | revoke & delete stored token (pauses that user's links) |
| `GET /forms/{id}/drive-spreadsheet/` | link status, `drive_item_id`, `open_url`, `last_synced_at`, `last_error` |
| `POST /forms/{id}/drive-spreadsheet/` `{parent_id?, file_format}` | create sheet (parent default: `Forms` folder in main workspace, auto-created) |
| `POST /forms/{id}/drive-spreadsheet/sync/` | force resync now |
| `DELETE /forms/{id}/drive-spreadsheet/` | unlink (file stays in Drive) |
| `GET /forms/{id}/drive-spreadsheet/file/` | `fake` mode only: download the file (`open_url` points here) |

Abilities: `GET` needs `responses_list`, `file/` `responses_export`, the others `drive_link_manage`
(explicit editor+ access). All return 404 when `DRIVE_INTEGRATION_ENABLED` is off. Errors:
`drive_not_connected`, `drive_spreadsheet_exists`, `drive_spreadsheet_broken`.

### Versions, definitions, templates, PDF (P2 unless noted)
| Method & path | Notes | Ability |
|---|---|---|
| `GET /forms/{id}/versions/` · `GET /forms/{id}/versions/{n}/` | history & preview of any published snapshot | `versions_list` |
| `POST /forms/{id}/versions/{n}/restore/` | copies snapshot into the draft (does not publish) | `version_restore` |
| `GET /forms/{id}/definition/` | export form definition JSON | `retrieve` |
| `POST /forms/import/` `{definition}` or multipart file (`format: forms-json` P2, `google-forms` \| `framaforms` P3) | creates a new draft form; returns import report | auth |
| `GET /templates/?category=` · `POST /forms/` `{template: id}` | template gallery (global; organisation scope P3) | auth |
| `GET /forms/{id}/pdf/?kind=blank\|summary` · `GET /forms/{id}/responses/{rid}/pdf/` | server-rendered PDF (WeasyPrint, already needs cairo/pango like Drive's image) | `retrieve` / `responses_list` |
| `GET /forms/{id}/quotas/` | remaining places & waitlist size per quota'd option | `responses_list` |

### Response handling (P3)
| Method & path | Notes | Ability |
|---|---|---|
| `PATCH /forms/{id}/responses/{rid}/` `{status, assignee}` | triage; assignment sends `response_assigned` email | `response_triage` |
| `GET\|POST /forms/{id}/responses/{rid}/notes/` · `PATCH\|DELETE …/notes/{nid}/` | internal notes | `response_notes` |
| `GET /forms/{id}/responses/?status=&assignee=me` | filters | `responses_list` |
| `GET /forms/{id}/stats/?from=&to=` | completion analytics (views, starts, submits, drop-off) | `responses_list` |

### Forms external API (resource server, P2)
`/external_api/v1.0/` via `lasuite.oidc_resource_server`, routes/actions whitelisted with an
`EXTERNAL_API` setting exactly like Drive: `forms` (`list`, `retrieve`, `create`), `responses`
(`list`, `retrieve`), `users` (`me`). Documented in Menshen's `docs/la-suite.md` table (resources
`form`, `form-response`) so other apps (Bureaublad widget, Docs report, Calendars) obtain scoped
tokens via token exchange.

### Misc
`GET /config/` (Drive's ConfigView + `DRIVE_INTEGRATION_ENABLED`, `DRIVE_APP_URL`,
`FORMS_ALLOW_PUBLIC_RESPONSES`, `FORMS_CAPTCHA_BACKEND`, `FORMS_RESPONSE_FILE_MAX_SIZE`) ·
`GET /entitlements/` (P3) · OIDC routes from `lasuite.oidc_login.urls` · dockerflow heartbeats.
**Throttles on authoring API:** the search endpoint (`/forms/search/`) uses a 10/min per-user
throttle to prevent resource exhaustion on large form collections. The `regenerate-slug` action
uses a 5/min per-user throttle to prevent link thrashing.

## 2. Respondent API (public, separate viewset)

Separate router prefix `/public/forms/` so that permission classes, throttles, CORS and caching
are isolated from authoring endpoints. Identified by `slug`, never by UUID.

| Method & path | Notes |
|---|---|
| `GET /public/forms/{slug}/` | published schema (`FormVersion.schema`) + respondent context: `{can_respond, reason: closed\|not_yet_open\|login_required\|not_invited\|already_responded, closed_reason?: manual\|schedule\|full (with closed), closed_message?, opens_at? (with not_yet_open: schema is then only the title), user_email?, captcha_challenge?}`. Submitting before the opening date: 403 `form_not_open`; after closing / when full: 403 `form_closed`. Never exposes draft, accesses, counts. `Cache-Control: private, max-age=0`. |
| `POST /public/forms/{slug}/responses/` | submit `{version, answers, respondent_email?, send_copy?, captcha?, client_id?}` → 201 `{confirmation_message, edit_url?}`; 409 if the version is stale **and** incompatible (removed required question) → client reloads schema; compatible stale versions are accepted. |
| `POST /public/forms/{slug}/files/` `{question_id, filename, size, mimetype}` | P2: returns presigned PUT policy + `file_id` |
| `POST /public/forms/{slug}/files/{file_id}/upload-ended/` | P2: triggers malware analysis |
| `GET\|PUT /public/forms/{slug}/responses/{rid}/?token=` | P2: edit own response |
| `GET\|PUT\|DELETE /public/forms/{slug}/draft/` | P2: save & resume (signed-in respondents only) |
| `POST /public/forms/{slug}/verify-email/` `{verification_id, code}` | P2: confirm typed email → creates the pending response |

Respondent query parameters (P2): `?p.<question_key>=value` (pre-fill; validated like answers,
silently dropped if invalid) and `?h.<hidden_key>=value` (hidden fields; the respond page forwards
them in the submit payload as `hidden: {key: value}`; hidden values are returned as `hidden_values` in the responses list/detail and exported as one column per key, after the question columns). The editor's "Get pre-filled link" builds the URL
client-side from the author's sample answers.

`GET /public/forms/{slug}/` additionally returns, when relevant: `quota_status`
`{option_id: "available"|"full"|"waitlist"}` (never exact counts to respondents), `autofill`
values for signed-in users, and `draft` (if a server-side draft exists). Submissions with
`collect_email=input_verified` return `202 {verification_id}` instead of 201.

Server-side submit pipeline (single DB transaction except side-effects):
1. throttle checks (per IP, per form) → 429;
2. `can_respond` checks; honeypot / captcha verify;
3. validate answers against the **version's** schema via the question-type registry
   (required, types, option ids exist, validation rules, condition-aware: visibility evaluated top-down, answers of hidden questions dropped, hidden questions
   neither required nor validated — see 10-pages-and-conditions);
4. `select_for_update` on the Form row → `number = response_count + 1`; create Response; update counters.
   The unique answer check (`ResponseUniqueValue`) uses a separate row-level lock on the side table
   to avoid contention on the Form row.
5. `transaction.on_commit`: enqueue `notify_new_response(response_id)`, `send_respondent_receipt`
   (if applicable), and `mark_drive_sheet_dirty(form_id)`.

## 3. Throttling (via `lasuite.drf.throttling.MonitoredScopedRateThrottle`)
| Scope | Default | Key |
|---|---|---|
| `response_submit` | 30/min | client IP (from `X-Forwarded-For` trusted proxy) |
| `response_submit_form` | 600/min | form slug |
| `public_form_read` | 120/min | IP |
| `file_upload_policy` | 20/min | IP |
| `user_list_burst` / `_sustained` | 30/min / 180/h | user (Drive defaults) |
| `drive_sync_manual` | 6/min | user |
| `export` | 10/h | user |

## 4. Error codes worth standardising
`form_closed`, `form_not_published`, `login_required`, `not_invited`, `already_responded`,
`version_outdated`, `option_full`, `answer_not_unique`, `email_verification_failed`, `answer_invalid` (with per-question `errors: {qid: [{code, detail}]}`),
`captcha_failed`, `draft_conflict` (412), `drive_not_connected`, `drive_file_missing`,
`drive_file_locked`.
