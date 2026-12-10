# 03 — Data model

All models inherit Drive's `BaseModel` (UUID pk, `created_at`, `updated_at`, `full_clean()` on save).
Tables are prefixed `forms_`. Roles and link choices are imported from
`lasuite.drf.models.choices` (`RoleChoices`, `PRIVILEGED_ROLES`, `LinkReachChoices`).

## 1. Entity diagram

```mermaid
erDiagram
    User ||--o{ FormAccess : has
    User ||--o{ Form : creates
    Form ||--o{ FormAccess : "shared via"
    Form ||--o{ Invitation : "pending shares"
    Form ||--o{ Question : "draft content"
    Form ||--o{ FormVersion : "published snapshots"
    Form ||--o{ Response : receives
    Form ||--o{ RespondentInvitation : "restricted respondents (P2)"
    Form ||--o{ NotificationSubscription : "per user"
    Form ||--o| DriveSpreadsheetLink : "linked sheet"
    FormVersion ||--o{ Response : "answered against"
    Response ||--o{ ResponseFile : "uploads (P2)"
    User ||--o| DriveConnection : "offline token"
    Form ||--o{ FormFavorite : ""
    Response ||--o{ EmailDelivery : "notifications sent"
    Form ||--o{ ResponseDraft : "save & resume (P2)"
    Form ||--o{ EmailVerification : "typed-email checks (P2)"
    Response ||--o{ ResponseNote : "internal notes (P3)"
    Form ||--o{ FormDailyStats : "completion analytics (P3)"
    Form }o--o| FormTemplate : "created from (P2/P3)"
```

## 2. Models

### `User` (`forms_user`)
Same as Drive: `sub`, `full_name`, `short_name`, `email`, `admin_email` (USERNAME_FIELD), `language`,
`timezone`, `is_device`, `is_staff`, `is_active`, `claims`, `last_release_note_seen`.
`_convert_valid_invitations()` on first save (Drive behaviour). No `column_preferences`.

### `Form` (`forms_form`)
| Field | Type | Notes |
|---|---|---|
| `title` | Char(255) | default "Untitled form" (translated at creation) |
| `description` | Text | plain text + autolinks (P1); limited markdown (P2) |
| `creator` | FK User, RESTRICT | |
| `slug` | Char(16), unique | random URL-safe id for `/f/{slug}` (not the UUID: unguessable, short, regenerable) |
| `status` | Choice | `draft` (never published) / `published` / `closed` |
| `accepting_responses` | Bool | manual toggle; effective state also considers schedule & caps |
| `opens_at`, `closes_at` | DateTime (tz-aware) null | schedule. **Live settings** (like `accepting_responses`, not part of the draft nor of the versions): applied at once, no `draft_revision` bump, `PATCH` without `If-Match` when only these fields are sent. `closes_at` > `opens_at`. Open from `opens_at` (included) until `closes_at` (excluded). Not copied by duplicate |
| `max_responses` | PositiveInt ≥ 1, null | live cap, ≤ `FORMS_MAX_RESPONSES_PER_FORM`; the effective limit is the lowest of both |

**Effective state** (`Form.response_state`, computed from the clock and `response_count`, nothing
stored, no beat task): `draft` (never published) → `closed_manual` (switch off, `closed` status,
trash, blocked) → `not_yet_open` → `closed_schedule` → `closed_full` → `open`. `is_open` is
`response_state == "open"` and is re-checked under the row lock when a response is stored, so the
last place cannot be taken twice. Notification mails and the digest do not depend on it.
| `response_reach` | Choice | `public` / `authenticated` / `restricted` (reuses `LinkReachChoices` values) |
| `link_reach`, `link_role` | Choice | **edit-side** link sharing, same semantics as Drive (default `restricted`) |
| `settings` | JSONB (pydantic `FormSettings`) | see below |
| `theme` | JSONB (pydantic `FormTheme`) | header image key (P2); no colour theming |
| `current_version` | FK FormVersion null | last published snapshot |
| `draft_revision` | PositiveInt | incremented on each editor save → optimistic concurrency (`If-Match`) |
| `has_unpublished_changes` | Bool | maintained on save/publish |
| `response_count` | PositiveInt | denormalised counter (updated in the submit transaction with `F()`) |
| `last_response_at` | DateTime null | |
| `option_counts` | JSONB | P2: `{question_id: {option_id: n}}` for quota'd options, maintained in the submit/delete transaction |
| `created_from_template` | FK FormTemplate null | P2 |
| `deleted_at`, `hard_deleted_at` | DateTime null | trash, 30-day cutoff, purge job (Drive semantics, flat — no ancestors) |
| `duplicated_from` | FK self null | |

`FormSettings` (pydantic, versioned with `schema_version`):
```python
class FormSettings(BaseModel):
    collect_email: Literal["none", "verified", "input", "input_verified"] = "none"  # input_verified: P2
    hidden_fields: list[str] = []              # keys captured from ?h.<key>=… (same slug pattern, ≤64 chars, unique, max 20); published with the version
    allow_save_and_resume: bool = False        # P2: server-side drafts, signed-in respondents only
    respondent_teams: list[str] = []           # P2: restrict reach to People teams (with response_reach=restricted)
    calendar_event: dict | None = None         # P2: {title, start, end, location, url} → .ics in confirmation/receipt
    response_statuses: list[str] | None = None # P3: custom labels; default New/In review/Done/Rejected
    send_respondent_copy: Literal["off", "opt_in", "always"] = "off"
    limit_one_response: bool = False           # requires response_reach != public, else best-effort
    allow_response_edit: bool = False          # P2
    show_progress_bar: bool = True             # P2 (sections)
    shuffle_questions: bool = False            # P2
    confirmation_message: str = ""             # default i18n text used when empty
    allow_submit_another: bool = True
    closed_message: str = ""
    privacy_notice: str = ""                   # shown above submit button
    retention_mode: Literal["none", "after_days", "on_date"] = "none"   # P2a: response retention
    retention_days: int | None = None          # after_days: delete each response N days after submission
    retention_date: date | None = None         # on_date: delete all responses on that date (e.g. after an event)
    is_quiz: bool = False                      # P3
    anonymous: bool = False                    # P2a: never store respondent/email on Response; requires collect_email="none"
    results_min_responses: int = 0             # P2a: hide results (text answers or all) from viewers below N responses
    results_threshold_scope: Literal["text", "all"] = "text"
    send_results_on_close: bool = False        # P2b: results report to viewers when the form closes
```

### `Question` (`forms_question`) — **draft** content edited live
| Field | Type | Notes |
|---|---|---|
| `form` | FK Form CASCADE | |
| `id` | UUID | **stable across versions**: answers are keyed by it |
| `position` | PositiveInt | ordering; reorder endpoint rewrites positions in one transaction |
| `type` | Choice | see 01 §3 |
| `title` | Text | |
| `description` | Text | |
| `required` | Bool | |
| `config` | JSONB | type-specific, validated by registry pydantic model |
| `validation` | JSONB null | e.g. `{"kind":"email"}`, `{"kind":"number","min":0,"max":10}`, `{"kind":"length","max":280}`, `{"kind":"regex","pattern":"…","message":"…"}` |
| `condition` | JSONB null | P2 visibility rule: `{"match":"all\|any","rules":[{"question","op","value"}]}` on earlier questions — see 10-pages-and-conditions |
| `key` | Slug(64) null | stable human-readable key for pre-filled links (`?p.<key>=…`), exports & external API. Generated on create from the title (unaccented, lowercase, `_` between words, `_2`, `_3` on collision; fallback `question`), never changed by a title edit, editable (`^[a-z0-9][a-z0-9_-]*$`, unique per form → 400 `key_taken`). Null for block types. Frozen in `FormVersion.schema` |
| `unique_answers` | Bool | P2: reject a submission whose (normalised) answer already exists for this form |
| `autofill` | Choice null | P2: `full_name` / `email` / `organization_name` / `organization_id` — prefilled from OIDC claims for signed-in respondents |
| `autofill_locked` | Bool | P2: respondent can't change the autofilled value (value re-taken server-side at submit) |

Example `config` payloads:
```jsonc
// single_choice / multiple_choice / dropdown
{"options": [{"id": "o1", "label": "Paris", "quota": 20}, {"id": "o2", "label": "Lyon", "quota": null}],
 "allow_other": true, "shuffle": false, "min_selected": null, "max_selected": 2,
 "quota_full_behavior": "disable"}   // P2 quotas: "disable" | "waitlist"
// consent (P2)
{"text": "I agree that my data is processed for …", "link": "https://…/privacy"}
// linear_scale
{"min": 1, "max": 5, "min_label": "Bad", "max_label": "Great"}
// number (answer: JSON number; all keys optional, step counts from min, decimals = max decimal places)
{"min": 0, "max": 20, "step": 0.5, "decimals": 1}
// rating (answer: integer 1..max, max 3-10)
{"max": 5}
// time (answer: "HH:MM" 24h; min/max optional "HH:MM")
{"min": "08:00", "max": "22:00"}
// choice_grid / checkbox_grid
{"rows": [{"id":"r1","label":"Food"}], "columns": [{"id":"c1","label":"Good"}], "one_per_column": false}
// file_upload
{"max_files": 1, "max_size_mb": 10, "accept": ["application/pdf", "image/*"]}
```
Option/row/column ids are short stable ids generated client-side — renaming an option keeps
historical answers attached to it.

### `FormVersion` (`forms_form_version`) — immutable published snapshot
| Field | Type | Notes |
|---|---|---|
| `form` | FK | |
| `number` | PositiveInt | 1, 2, 3… unique with form |
| `schema_version` | Char(16) | `v1`, `v2`… incremented when the question type schema changes (new types added, config fields removed). Used by the respondent page to select a legacy renderer for old versions. |
| `schema` | JSONB | full serialised form: title, description, settings subset needed by respondents, ordered questions with config/validation/logic |
| `published_by` | FK User | |
| `published_at` | DateTime | |

Why snapshots: (1) respondents always get a coherent form even while the author is mid-edit;
(2) each response knows exactly which question text it answered; (3) exports and the Drive sheet
build their column list from the **union of all versions' questions** ordered by latest version,
with deleted questions appended and suffixed "(deleted)".

### `Response` (`forms_response`)
| Field | Type | Notes |
|---|---|---|
| `form` | FK, indexed with `submitted_at` | |
| `form_version` | FK FormVersion PROTECT | |
| `respondent` | FK User null | set when authenticated |
| `respondent_email` | Email null | verified (from user) or typed (`collect_email=input`) |
| `email_verified` | Bool | |
| `answers` | JSONB, GIN index | `{question_id: value}` — see value shapes below |
| `submitted_at` | DateTime | |
| `updated_at` | (BaseModel) | edits after submit (P2) |
| `edit_token_hash` | Char null | sha256 of the secret in the edit link (P2) |
| `number` | PositiveInt | per-form sequence (#1, #2 …) shown in UI & sheet |
| `client_fingerprint` | Char null | hash(cookie id) for best-effort anonymous one-response; **no raw IP stored** |
| `hidden_values` | JSONB | `{key: value}` from `?h.<key>=…`, only keys declared in the **published version's** `hidden_fields` (others silently dropped, blank values ignored), values coerced to text; a value over 500 chars is rejected with 400 `hidden_value_too_long` (attr `hidden.<key>`), not truncated |
| `waitlisted` | Bool | P2: true when accepted onto a quota waitlist; `waitlist_position` computed by `submitted_at` |
| `status` | Char(32) | P3: `new` (default) / `in_review` / `done` / `rejected` or custom label |
| `assignee` | FK User null | P3 |
| `status_changed_at` | DateTime null | P3 |

Quota enforcement (P2): at submit, inside the same `select_for_update` on the Form row, count
non-waitlisted responses per quota'd option (from `answers` via JSONB, cached counter in
`Form.option_counts` JSONB maintained in the same transaction). Full → `answer_invalid` with code
`option_full` (behaviour `disable`) or `waitlisted=True` (behaviour `waitlist`). Deleting a
non-waitlisted response promotes the oldest waitlisted one for that option and enqueues a
`waitlist_promoted` email.

Unique answers (P2): normalised value (trim, casefold; emails lowercased) stored in a side table
`ResponseUniqueValue(form, question_id, value_hash)` with a unique constraint → race-free check.

Constraint: `UniqueConstraint(form, respondent, condition=Q(respondent__isnull=False))`
only enforced when `limit_one_response` (checked in service layer + partial index helper).

Answer value shapes (validated by registry at submit):
| Type | Value |
|---|---|
| short/long text, email | `"string"` |
| number | `12.5` |
| single_choice, dropdown | `{"option": "o1"}` or `{"other": "free text"}` |
| multiple_choice | `{"options": ["o1","o3"], "other": "…"}` |
| linear_scale, rating | `4` |
| date / time | `"2026-11-08"` / `"14:30"` |
| grids | `{"r1": "c2", "r2": "c1"}` / `{"r1": ["c1","c2"]}` |
| file_upload | `["<ResponseFile uuid>", …]` |
| consent | `{"accepted": true, "at": "2026-11-08T14:03:00Z", "text_sha256": "…"}` (server-set timestamp & hash of the exact text in the answered version) |

### `ResponseFile` (`forms_response_file`) — P2
`response` (FK null until submit), `form`, `question_id`, `filename`, `mimetype`, `size`, `file_key`
(`forms/{form_id}/responses/{id}/{filename}`), `upload_state` (pending/analyzing/ready/suspicious),
`malware_detection_info`. Upload via presigned PUT **before** submission (claimed by the response on
submit; unclaimed pending files purged after 24 h).

### `FormAccess` (`forms_form_access`) & `Invitation` (`forms_invitation`)
Exactly Drive's `ItemAccess` / `Invitation` (user **or** team, role; unique constraints; invitation
validity; `get_abilities`). No ancestors → simpler `get_role`.

### `RespondentInvitation` (`forms_respondent_invitation`) — P2
Allow-list for `response_reach=restricted`: `form`, `email`, `invited_by`, `sent_at` (null if the
author only added the address without emailing it), `responded_at`. Distinct from `Invitation`
(which grants *edit/view* access). In P1, restricted forms are limited to users holding a
`FormAccess` (i.e. internal testing); the allow-list arrives in P2.

### `FormFavorite`, `LinkTrace`
As in Drive (`LinkTrace` makes forms opened via edit-link appear in *Shared with me*).

### `NotificationSubscription` (`forms_notification_subscription`)
| Field | Type |
|---|---|
| `form`, `user` | FK (unique together) |
| `mode` | `off` / `each` / `daily_digest` |
| `last_digest_at` | DateTime null — end of the window of the last digest sent |
| `include_answers` | Bool (default True — include answer values in the email body) |

Created automatically with `mode=each` for the creator; collaborators opt in from the Responses tab.

### `EmailDelivery` (`forms_email_delivery`)
Audit & idempotency for outgoing mails: `kind` (`response_notification`, `respondent_receipt`,
`response_digest`, `invitation`, `respondent_invitation`), `form`, `form` null for digests, `response` null, `digest_date` (local day of a digest; unique with kind + recipient), `recipient` (hashed after
retention), `status` (queued/sent/failed), `attempts`, `last_error`, `sent_at`. Unique
`(kind, response, recipient)` prevents duplicate sends on Celery retries.

### `Export` (`forms_export`)
Asynchronous export of a large response set: `form`, `requested_by`, `format` (`csv`/`xlsx`/`ods`),
`status` (`pending`/`done`/`failed`), `file_key` (default storage, `exports/<form>/<id>.<ext>`),
`response_count`, `expires_at` (set at creation, reset when done; the hourly beat task deletes
the file and the row after it). `EmailDelivery` gets a nullable `export` FK and the kind
`export_ready` (unique `(kind, export, recipient)`).

### `DriveConnection` (`forms_drive_connection`) — one per user
| Field | Type | Notes |
|---|---|---|
| `user` | OneToOne | |
| `refresh_token` | `EncryptedTextField` (fernet) | obtained with `offline_access` scope |
| `access_token`, `access_token_expires_at` | encrypted / DateTime | cache |
| `scopes` | Char | |
| `status` | `active` / `revoked` / `error` | `revoked` when refresh fails with `invalid_grant` |
| `connected_at`, `last_used_at` | DateTime | |

### `DriveSpreadsheetLink` (`forms_drive_spreadsheet_link`) — one per form
| Field | Type | Notes |
|---|---|---|
| `form` | OneToOne | |
| `owner` | FK User | whose DriveConnection is used (the user who linked it) |
| `drive_item_id` | UUID | file item in Drive |
| `drive_parent_id` | UUID | folder it was created in |
| `file_format` | `xlsx` / `ods` | |
| `status` | `active` / `syncing` / `error` / `paused` / `broken` | `broken` = file deleted in Drive / access lost |
| `dirty_since` | DateTime null | set on every new/edited/deleted response |
| `last_synced_at` | DateTime null | |
| `last_synced_response_count` | Int | |
| `last_error` | Text | shown in UI |
| `consecutive_failures` | Int | backoff & auto-pause after N |

### Anonymous mode — P2a
When `settings.anonymous` is on: `Response.respondent`, `respondent_email` and `client_fingerprint`
stay null and `submitted_at` is truncated to the day; one-response is enforced through
`AnonymousResponseToken(form, token_hash)` where `token_hash = HMAC(server_secret, form_id + user.sub)`
(unique per form), stored **without** a link to the response. Drafts (`ResponseDraft`) are disabled
for anonymous forms, edit-after-submit too. Switching anonymous **off** after responses exist is
forbidden (would mislead earlier respondents); switching it **on** applies only to new responses
and is shown in the editor.

### `FormBatch` (`forms_form_batch`) — P2b
`source_form`, `created_by`, `rows` JSONB (`[{suffix, viewer_email, opens_at, closes_at}]`),
`created_forms` M2M → Form. Copies keep `Form.batch` FK for "compare copies" (P3).

### `ResponseDraft` (`forms_response_draft`) — P2
Server-side "save & continue later" for signed-in respondents: `form`, `user` (unique together),
`form_version`, `answers` JSONB, `current_section`, `expires_at` (30 days). Deleted on submit.
Drafts are never visible to authors and never counted as responses.

### `EmailVerification` (`forms_email_verification`) — P2
For `collect_email=input_verified`: `form`, `email`, `code_hash` (6-digit code, also a magic link),
`pending_payload` (encrypted JSONB of the response awaiting confirmation), `attempts`,
`expires_at` (30 min), `verified_at`. On verification the response is created as normal. Throttled
per email and per IP; payloads purged on expiry.

### `ResponseNote` (`forms_response_note`) — P3
`response`, `author` (FK User), `body` (plain text), timestamps. Visible to users with
`responses_list`; editable/deletable by author or admins.

### `FormDailyStats` (`forms_form_daily_stats`) — P3
`form`, `date`, `views`, `starts`, `submits`, `section_dropoffs` JSONB `{section_id: count}`,
`completion_seconds_p50`. Incremented via Redis counters flushed hourly by Celery beat — no
per-respondent rows, no identifiers.

### `FormTemplate` (`forms_form_template`) — P2 (global) / P3 (organisation)
`title`, `description`, `category`, `definition` JSONB (same schema as JSON import/export),
`scope` (`global` / `organization`), `organization_id` (from OIDC claim, P3), `created_by`,
`is_active`. Organisation defaults (privacy notice, header image) in `OrganizationSettings`
(`organization_id` PK, `defaults` JSONB) — P3.

### Form definition JSON (import / export / templates) — P2
A documented, versioned schema (`"$schema": "https://…/forms-definition/v1.json"`) = title,
description, settings (minus sharing), theme, ordered questions with `key`, `type`, `config`,
`validation`, `logic`. Used by JSON export/import, templates, and the P3 Google Forms / Framaforms
importers (which map their formats to it; unsupported features reported in an import summary).

## 3. Abilities (`Form.get_abilities(user)`)

Same structure as Drive; role from explicit access or edit-link definition.

| Ability | reader | editor | administrator | owner |
|---|:-:|:-:|:-:|:-:|
| `retrieve` (see questions & settings) | ✓ | ✓ | ✓ | ✓ |
| `responses_list` / `responses_export` / view summary (explicit access only) | ✓ | ✓ | ✓ | ✓ |
| `update` (edit questions, settings, theme) | | ✓ | ✓ | ✓ |
| `publish`, `toggle_accepting` | | ✓ | ✓ | ✓ |
| `responses_delete` | | | ✓ | ✓ |
| `drive_link_manage` (create/unlink sheet) | | ✓ | ✓ | ✓ |
| `accesses_view` | ✓ | ✓ | ✓ | ✓ |
| `accesses_manage`, `link_configuration` | | | ✓ | ✓ |
| `duplicate`, `favorite` | ✓ (auth) | ✓ | ✓ | ✓ |
| `destroy` (trash) | | | ✓ | ✓ |
| `restore`, `hard_delete`, `invite_owner` | | | | ✓ |
| `notifications_subscribe` | ✓ | ✓ | ✓ | ✓ |
| `versions_list` (history, preview) | ✓ | ✓ | ✓ | ✓ |
| `version_restore` (restore as draft) | | ✓ | ✓ | ✓ |
| `response_notes` (read/add notes, P3) | ✓ | ✓ | ✓ | ✓ |
| `response_triage` (status, assign, P3) | | ✓ | ✓ | ✓ |

> Should *reader* see responses? Responses can contain personal data; in Google Forms only editors
> see responses. **Decision:** introduce no new role; *reader* = "can view responses". Shown in the
> ShareModal role descriptions as "Viewer — can see the form and its responses". Revisit if DPOs object
> (open question Q4 in roadmap). Responses are only visible through an **explicit** access (user
> or team): a role granted by the edit link (`link_reach`/`link_role`) never exposes responses.
>
> **Note on anonymous forms:** when `settings.anonymous` is on, the author sees response numbers
> and answer content but no respondent identity. The "Viewer" role on an anonymous form sees the
> same anonymised data.

Respondent-side check (`Form.can_respond(user, invitation_email=None)`): form not deleted, status
`published`, effective accepting (toggle ∧ schedule ∧ cap), and reach:
`public` → anyone; `authenticated` → logged-in; `restricted` → user email in
`RespondentInvitation` list **or** user belongs to one of `settings.respondent_teams` (P2) **or**
user has any FormAccess (so collaborators can test).

## 4. Indexing & performance notes
- `Response(form, -submitted_at)` btree; `answers` GIN (`jsonb_path_ops`) for P2 filters.
- Summaries computed with SQL over JSONB (`jsonb_each`, `jsonb_array_elements_text`) per question type,
  cached in Redis keyed by `(form_id, response_count, version)`; recomputed lazily.
- `response_count` via `F("response_count") + 1` inside the submit transaction; `number` taken from
  it (`select_for_update` on the Form row).
- **Lock scope:** `select_for_update` on the Form row covers quota checks and response count. The
  unique answer check (`ResponseUniqueValue`) uses a row-level lock on the side table, *not* the
  Form row, to reduce contention.
- **Long answers:** for forms with > 50k responses, consider moving `Response.answers` to a separate
  `ResponseAnswerDetail` table to avoid carrying large JSONB blobs in every response retrieval.
