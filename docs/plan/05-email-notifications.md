# 05 — Email notifications

Requirement: **Forms must send emails on submission.** Two audiences:

| Kind | Recipient | Trigger | Phase |
|---|---|---|---|
| `response_notification` | Each collaborator with `NotificationSubscription.mode = each` | New response (and, P2, edited response) | P1 |
| `respondent_receipt` | The respondent | Submit, when `send_respondent_copy` = `always`, or `opt_in` and the box was ticked | P1 |
| `digest` | Collaborators with `mode = daily_digest` | Celery beat, hourly, each run mails the users for whom it is `NOTIFICATION_DIGEST_HOUR` (default 8) in their timezone | P1 (done) |
| `invitation` | Invited collaborator | Share with email (Drive behaviour) | P1 |
| `respondent_invitation` | Allow-listed respondent | Author clicks "Send invitations" on restricted form | P2 |
| `export_ready` | Requesting user | Large async export finished | P1 |
| `drive_sync_failed` | Link owner | Sheet sync paused after N consecutive failures | P1 |
| `rule_email` | Configured address | Conditional rule matches (P3) | P3 |
| `email_verification` | Respondent-typed address | `collect_email=input_verified` submit: 6-digit code + magic link, neutral wording, no answers included | P2 |
| `waitlist_confirmation` / `waitlist_promoted` | Respondent (verified email) | Accepted onto a quota waitlist / promoted to a freed place | P2 |
| `response_assigned` | Collaborator | A response is assigned to them | P3 |

Registration forms with `settings.calendar_event` attach an `.ics` (`METHOD:PUBLISH`, generated with
`icalendar`) to the respondent receipt and to the confirmation page (download link). P3: add the
event directly in La Suite Calendars via Menshen when the respondent is signed in.

**Daily digest (implemented).** `send_daily_digests` (beat, hourly) queues `send_user_digest(user_id,
local_date)` for each active user with a `daily_digest` subscription whose local time (`User.timezone`,
else `TIME_ZONE`) is in `NOTIFICATION_DIGEST_HOUR`. The task builds **one mail per user and day**
for all their digest forms: per form the title, the count of responses with
`last_digest_at < submitted_at <= now` (first digest: the last 24 h), a link to the responses page
and, with `include_answers`, the 3 latest responses with up to 5 answers each (`build_answer_rows`).
Nothing is sent without new responses. Only forms where the user still has `responses_list`
(not deleted, not hard deleted) count. Idempotency: `EmailDelivery(kind=response_digest,
digest_date=<local day>, recipient)`, unique, `form` null; `last_digest_at` of the included
subscriptions advances only after the mail left (a replay of a sent day only closes the window).
**Unsubscribe in a multi-form mail:** unsubscribe tokens are per subscription, so each form block
has its own "Turn off for this form" link and the `List-Unsubscribe` header names the first
form's subscription (alphabetically); there is no global footer link.

## 1. Pipeline

```mermaid
sequenceDiagram
    participant R as Respondent
    participant API as Django (public submit)
    participant DB as Postgres
    participant Q as Celery (queue "mail")
    participant SMTP
    R->>API: POST /public/forms/{slug}/responses/
    API->>DB: INSERT Response (tx)
    API-->>R: 201 confirmation (fast, no SMTP in request)
    API->>Q: on_commit → notify_new_response(rid)
    API->>Q: on_commit → send_respondent_receipt(rid)  [if applicable]
    Q->>DB: load subscriptions, create EmailDelivery rows (unique kind+response+recipient)
    Q->>SMTP: send (per recipient, in recipient's language)
    Q->>DB: status=sent / failed (+retry with backoff, max 5)
```

Differences from Drive (which sends invitation mails synchronously in the request): Forms sends
**all** mail through Celery on a dedicated `mail` queue (`CELERY_TASK_ROUTES`), because the
submission endpoint is anonymous, high-volume and must not leak SMTP latency or errors.

Implementation sketch (`core/tasks/mail.py`):
```python
@app.task(bind=True, max_retries=5, autoretry_for=(SMTPException,), retry_backoff=True)
def notify_new_response(self, response_id):
    response = Response.objects.select_related("form", "form_version").get(pk=response_id)
    subs = NotificationSubscription.objects.filter(form=response.form, mode="each") \
             .select_related("user").filter(user__is_active=True)
    for sub in subs:
        if not response.form.get_abilities(sub.user)["responses_list"]:
            continue  # lost access since subscribing
        delivery, created = EmailDelivery.objects.get_or_create(
            kind="response_notification", response=response, recipient=sub.user.email)
        if delivery.status == "sent":
            continue
        with translation.override(sub.user.language):
            send_templated_mail("response_notification", to=sub.user.email,
                                context=build_response_context(response, sub.include_answers))
        delivery.mark_sent()
```

Burst protection: if a form receives more than `NOTIFY_BURST_THRESHOLD` (default 20) responses in
10 minutes, per-response mails for that form switch automatically to one **"20+ new responses"**
summary mail every 10 minutes (Redis counter + `countdown`). This avoids flooding inboxes when a
link goes viral.

## 2. Templates (MJML, Drive pipeline)

`src/mail/mjml/` → `make mails-build` → `core/templates/mail/{html,text}/`:
- `partial/header.mjml`, `partial/footer.mjml` (brand name `EMAIL_BRAND_NAME`, logo `EMAIL_LOGO_IMG`,
  "You receive this because…" + manage-notifications link)
- `invitation.mjml` (copied from Drive, wording adapted)
- `response_notification.mjml`
- `response_digest.mjml` (done: one block per form, own footer without the per-form partial)
- `respondent_receipt.mjml`
- `respondent_invitation.mjml` (P2)
- `export_ready.mjml`, `drive_sync_failed.mjml`

**`response_notification`** content:
```
Subject: New response to “{form_title}” (#{number})
[logo]
{form_title} received a new response.
Submitted {date} · {respondent_email or "Anonymous"}

  Q: What city?            A: Paris
  Q: Comments              A: Lorem ipsum… (truncated to 300 chars)
  … ({n} more answers)

[ View response ]   [ Open spreadsheet in Drive ]  (if linked)
Manage notifications for this form · Turn off
```
- Answers rendered via the type registry's `render_text(value, question)`; file answers are listed
  by name only (no links to files in email).
- `include_answers=False` → only the header + button (for sensitive forms). Author-level form
  setting `notifications_include_answers` (P2) can force this off for everyone.

**`respondent_receipt`** content: form title, submitted date, all question/answer pairs,
optional edit link (P2), the form's privacy notice, and a "You received this because you asked for
a copy" footer. **No author-controlled HTML** — only escaped plain text from title/description/
questions, so a form cannot be used to send arbitrary phishing HTML from our domain.

## 3. Anti-abuse for respondent receipts
A public form + "send a copy to the typed address" = an open mail relay. Mitigations:
1. `FORMS_RESPONDENT_RECEIPT_MODE=verified_only` (default): receipts only go to **verified**
   emails (authenticated respondent). Typed emails get no receipt.
2. If an operator sets `any`: require captcha on that form, rate-limit receipts per recipient
   address (3/hour) and per form (100/hour), and send through a separate `EMAIL_FROM` with a
   neutral subject "Copy of your responses".
3. Receipts are never sent for `response_reach=public` forms without captcha.

## 4. Settings
`EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`EMAIL_USE_TLS/SSL`, `EMAIL_FROM`, `EMAIL_BRAND_NAME`, `EMAIL_LOGO_IMG`, `EMAIL_URL_APP`
(Drive names) + `NOTIFY_BURST_THRESHOLD`, `NOTIFICATION_DIGEST_HOUR`,
`FORMS_RESPONDENT_RECEIPT_MODE`. Dev: mailcatcher on `localhost:8703`.

## 5. Unsubscribe & compliance
- Each notification has a signed one-click link (`TimestampSigner`, Calendars' RSVP pattern) to
  `/api/v1.0/notifications/unsubscribe/?t=…` → GET renders a confirm page, POST applies (prefetch-safe).
- `List-Unsubscribe` and `List-Unsubscribe-Post` headers on notification mails.
- `EmailDelivery.recipient` is replaced by a hash after 90 days.

## 6. Tests
- Unit: context builders per question type; truncation; language override; burst switch.
- Task: idempotency (task run twice → one mail); lost access → no mail; SMTP failure → retry.
- API: submit triggers `on_commit` tasks (use `django_capture_on_commit_callbacks`); receipt mode
  matrix (`verified_only` × reach × opt-in).
- Mail rendering snapshot tests for HTML and text versions.

## 7. Implementation notes (Milestone 2, chunk 1)
- Tasks are split: `notify_new_response` only counts (Django cache: `notify_burst:{form}` over
  `NOTIFY_BURST_WINDOW` = 600 s) and dispatches `send_response_notifications` (per-response mails,
  retried, idempotent through `EmailDelivery`). Past `NOTIFY_BURST_THRESHOLD` responses, mails stop,
  suppressed responses are counted and one `send_response_summary` ("N new responses", no answers)
  is scheduled with `countdown` per window (guarded by a cache `add` lock). Kind `response_summary`.
- `EmailDelivery` fields: `kind, form, response, recipient, status (pending/sent/failed), error,
  sent_at` (no `attempts`); summaries have no response, so they are only audited, not deduplicated.
- Only the **creator** (and the owner of a duplicate) is subscribed by default; collaborators opt in.
- Unsubscribe token: `TimestampSigner(salt="forms.notifications.unsubscribe")` over the
  subscription id, valid `NOTIFICATION_UNSUBSCRIBE_MAX_AGE` (90 days). The mail links to the app page
  `{EMAIL_URL_APP}/notifications/unsubscribe?t=` (to build); `List-Unsubscribe` points at the API.
- Generated `core/templates/mail/` is gitignored (built by `make mails-build` / in the image).

### Respondent receipt (chunk 2)
- The submit serializer takes `send_copy` (bool). The enqueue decision is made at submit time
  (`always`, or `opt_in` and `send_copy`); `send_respondent_receipt(response_id)` only resolves the
  recipient: the signed-in respondent at their **account email** (any reach, any mode), else, in
  `FORMS_RESPONDENT_RECEIPT_MODE=any`, the typed address, never on `response_reach=public`.
- Typed addresses are limited by cache counters per recipient (3/h, `FORMS_RECEIPT_RATE_PER_RECIPIENT`)
  and per form (100/h, `FORMS_RECEIPT_RATE_PER_FORM`); a refused one leaves a `failed` EmailDelivery
  ("rate limited"). Mail content: all answers (cut at 2000 chars), privacy notice of the published
  version, no unsubscribe link, `EmailDelivery.kind=respondent_receipt`.
- Frontend: bell (`features/notifications`) with modes each/off + include-answers switch (daily
  daily digest offered; its help text says "in the morning" because the hour is configurable); public page `/notifications/unsubscribe?t=` served by the
  default `try_files $uri.html`. The respond page shows the copy checkbox when `opt_in`.
