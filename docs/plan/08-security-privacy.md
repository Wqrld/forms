# 08 — Security & privacy

Forms is the first suite app whose **main write endpoint is open to anonymous internet users**.
That changes the threat model compared with Drive/Docs.

## 1. Threats & mitigations

| Threat | Mitigation |
|---|---|
| Spam / flood submissions | Per-IP + per-form throttles (`MonitoredScopedRateThrottle`, Meet pattern), honeypot field, optional self-hosted proof-of-work captcha (ALTCHA, no third-party tracking) per form or automatically when a form exceeds a rate threshold; `FORMS_MAX_RESPONSES_PER_FORM`; author can close the form instantly. |
| Phishing forms hosted on a gov domain ("enter your password") | Footer "Never submit passwords through this form" + **Report abuse** link (→ `abuse` email / admin flag `Form.is_blocked`); heuristic warning in editor when a question title matches password/IBAN/card patterns; operators can set `FORMS_ALLOW_PUBLIC_RESPONSES=False` or restrict public forms via entitlements (`can_create_public_form`, P3); admin action to block a form (respond page shows "This form has been disabled"). |
| Open mail relay via "send me a copy" | `FORMS_RESPONDENT_RECEIPT_MODE=verified_only` default; see 05 §3. No author HTML in mails. |
| XSS through author content (titles, descriptions, options) | Treated as plain text everywhere (React escaping); P2 limited markdown rendered with a whitelist sanitiser server-side (`nh3`); no `dangerouslySetInnerHTML` of raw content. |
| Formula injection in CSV/XLSX/ODS & Drive sheet | Prefix cells starting with `= + - @ \t \r` with `'`; set XLSX cells as explicit strings. Also guard numeric-looking strings (≥ 12 digits — potential credit card / national ID) by storing them as explicit strings, not numbers. |
| Malicious file uploads (P2) | Presigned PUT to a quarantine prefix, size/type limits enforced in the policy and re-checked, `lasuite.malware_detection` (same as Drive) before files become downloadable; downloads only for authors via media-auth signed requests, `Content-Disposition: attachment`; unclaimed uploads purged after 24 h. |
| Enumeration of forms | Respond URLs use random 12–16 char slugs (≥ 72 bits), not UUIDs; regenerate-slug action; `noindex` meta + `X-Robots-Tag: noindex` on `/f/*` (author can't opt into indexing in P1). |
| Clickjacking of authoring UI | `X-Frame-Options: DENY` everywhere except `/f/*` (which must be embeddable; contains no privileged actions). |
| CSRF on public submit | Public submit is a JSON API without session side-effects for anonymous users; for authenticated respondents DRF `SessionAuthentication` enforces CSRF — the respond page fetches the `csrftoken` like the rest of the app. |
| Stored Drive refresh tokens | Fernet-encrypted at rest (`DRIVE_TOKEN_ENCRYPTION_KEY`, `SecretFileValue`), never serialised, never logged; least scopes; user can disconnect; revoked on account deactivation; key rotation via `MultiFernet`. |
| Privilege escalation across forms | All abilities computed server-side (`get_abilities`), viewsets fetch forms via `resource_id` + access check (Drive pattern); tests per role × action matrix. |
| Response tampering | Answers validated against the exact `FormVersion`; option ids must exist; server ignores unknown keys; respondent identity taken from session, never from payload. |
| Pre-fill / hidden-field abuse (crafted links injecting values) | Pre-fill values are validated like answers and remain editable unless autofilled-and-locked (locked values are re-taken from the session server-side, never from the URL); hidden values limited to declared keys, ≤ 500 chars, treated as untrusted text in exports (formula guard). |
| Email-verification used for spam | Same receipt throttles (per address, per IP, per form), neutral template without author content, codes expire in 30 min, max 5 attempts. |
| Quota race conditions (overbooking) | Counters updated under `select_for_update` on the Form row in the submit transaction; tests with concurrent submits. |
| Denial of service through huge payloads | `DATA_UPLOAD_MAX_MEMORY_SIZE` for submit (e.g. 1 MB), per-question max length (default 10 000 chars), max questions per form, max options per question (500). |

## 2. Personal data (GDPR)

Roles: the **form author's organisation** is the controller for response data; the operator hosting
Forms is a processor. Product features supporting compliance:

- **Minimisation**: no IP addresses stored with responses (only used transiently for throttling in
  Redis with short TTL); `client_fingerprint` is a hashed random cookie id, not a device fingerprint.
- **Transparency**: per-form privacy notice shown above the submit button; P1 shows a default notice
  template the author must review before publishing a form that collects email.
- **Retention** (P2a): the author marks when responses are deleted (`FormSettings.retention_mode`):
  *never* (default), *N days after each submission*, or *all responses on a chosen date* (e.g. the
  day after an event). A daily Celery beat job (`purge_expired_responses`) hard-deletes expired
  responses and their files, updates `response_count`, and triggers a Drive sheet resync.
  - The respond page states it next to the privacy notice ("Your answers will be deleted on …" /
    "… N days after you submit"), as GDPR transparency requires.
  - Shortening the period or picking an earlier date asks for confirmation showing how many existing
    responses will be deleted at the next run; the rule applies to existing responses too.
  - Owners/subscribers get an email 7 days before an *on date* purge (needs M2 email pipeline);
    the responses page shows a banner with the deletion date.
  - Exports already downloaded and Drive spreadsheets that were unlinked are out of Forms' reach;
    the settings help text says so. Optional operator cap `FORMS_MAX_RETENTION_DAYS`.
  Trashed forms are purged after 30 days with their responses and files.
- **Rights**: authors can delete individual responses; respondents with an edit link (P2) can edit
  theirs; admins can search & delete responses by respondent email (admin action) for erasure requests.
- **Export**: CSV/XLSX/ODS, plus JSON (P2) for portability.
- **Logs**: no answer content in logs or Sentry (`before_send` scrubber drops `answers` keys);
  PostHog never on respondent pages and never with answer data.
- **Emails**: notification mails can exclude answers (`include_answers=False`) for sensitive forms.

## 3. Security testing plan
- Role × ability matrix tests for every viewset action (Drive style).
- Fuzz tests for the answer validators (hypothesis) per question type.
- Throttle tests (429 with expected headers).
- E2E: anonymous respondent cannot reach any `/api/v1.0/forms/…` data; embedded page works in iframe;
  authoring pages refuse framing.
- Pre-release: run `/security-review`-style audit + external pentest before first public deployment.
