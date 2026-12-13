# 01 — Product specification

## 1. Personas

| Persona | Goal | Typical use |
|---|---|---|
| **Author** (agent in an administration, teacher, team lead) | Build a form quickly, share it, get notified, analyse results | Event registration, internal survey, satisfaction poll, data collection |
| **Collaborator** | Co-edit a form or just look at responses | A colleague reviewing registrations |
| **Respondent (anonymous)** | Answer fast, on mobile, accessible | Citizen answering a public consultation |
| **Respondent (authenticated)** | Answer an internal form; identity auto-filled; may edit later | Staff survey restricted to the organisation |
| **Operator / admin** | Deploy, configure SMTP, Drive link, quotas | Self-hosting team |

## 2. Feature list

Legend: **P1** = MVP (v0.1), **P2** = v0.2, **P3** = later (Milestone 4), **P4** = exploratory.

### 2.1 Form management (Drive-like "explorer")
| Feature | Phase |
|---|---|
| Create blank form, rename, duplicate, delete → trash (30-day restore, like Drive) | P1 |
| Lists: *My forms*, *Shared with me*, *Recent*, *Favorites*, *Trash* | P1 (favorites P2) |
| Search forms by title | P1 |
| Status badge per form: Draft / Accepting responses / Closed; response count | P1 |
| ~~Right info panel~~ (dropped 2026-12-13: the list shows the essentials, details live in Collaborate, Send and Settings) | — |
| Templates gallery (event registration, feedback, contact, quiz…) | P2 |
| Folders / workspaces | P3 (probably never — use Drive for organisation) |

### 2.2 Editor
| Feature | Phase |
|---|---|
| Form title & description | P1 |
| Add / duplicate / delete / reorder (drag & drop + keyboard) questions | P1 |
| Question types (see §3) | P1/P2 |
| Required toggle, help text per question | P1 |
| Autosave draft with "Saved" indicator; **Publish** / **Publish changes** | P1 |
| Preview mode (exactly the respondent page) | P1 |
| **Pages** (page breaks, Back/Next, progress, validation per page) — see [10](10-pages-and-conditions.md) | P2 |
| **Conditional questions & pages** ("show only if *Are you coming?* is Yes"; all/any rules on earlier answers) — replaces Google-style "go to section" jumps, see [10](10-pages-and-conditions.md) | P2 |
| Answer validation: text (email, URL, number range, regex, length), checkbox min/max | P1 (basic) / P2 (regex) |
| Shuffle option order; "Other…" option | P2 |
| Images in header & questions | P2 |
| Organisation logo / header image on the respond page (no per-form colour themes, to stay consistent with La Suite) | P2 |
| Real-time co-editing (Y.js via a y-provider like Docs) | P3 — P1 uses optimistic locking + "someone else edited" toast |
| Quiz mode: points, correct answers, feedback, auto-grading, release scores | P3 |
| Import questions from another form | P3 |

### 2.3 Settings (per form)
| Setting | Phase |
|---|---|
| **Who can respond**: anyone with link / authenticated users / specific people (invite list) | P1 |
| Accepting responses on/off, custom "closed" message | P1 |
| Collect email: no / verified (authenticated identity) / respondent input | P1 |
| Collect email: respondent input **with email verification** | P2 |
| Limit to one response (authenticated only; anonymous = best-effort cookie) | P1 |
| Allow respondents to edit after submit (signed edit link) | P2 |
| Schedule open/close date, max number of responses | P2 |
| Confirmation message after submit, "Submit another response" link | P1 |
| Show summary of results to respondents | P3 |
| Data retention: author marks when responses are deleted — N days after submission, or all on a chosen date | P2 |
| Privacy notice text / link shown on the form (GDPR) | P1 |

### 2.4 Responses
| Feature | Phase |
|---|---|
| Summary tab: per-question aggregates (bar charts for choices, histogram for scale, list of text answers with "load more") | P1 |
| Table tab: data grid, sortable, paginated; click row → individual response | P1 |
| Individual tab: page through responses one by one; delete a response | P1 |
| Export CSV / XLSX / ODS download | P1 |
| **Linked spreadsheet in Drive** (create / link existing folder / unlink / resync) | **P1** |
| Filter responses (date range, answer value) | P2 |
| Delete all responses | P1 |
| Download all uploaded files as a zip | P2 |

### 2.5 Notifications (email)
| Feature | Phase |
|---|---|
| **Per-collaborator subscription: email on every new response** | **P1** |
| Daily digest instead of every response | P2 |
| **Respondent receipt ("send me a copy of my responses")** — always for verified email; opt-in checkbox for respondent-input email | **P1** |
| Rule-based emails ("if answer to Q3 = 'Paris' send to paris@…") | P3 |
| Invitation email when sharing the form (edit access) — same as Drive | P1 |
| Invitation email to respondents for *restricted* forms ("You're invited to fill…") | P2 |
| Outgoing webhooks on submission | P3 |

### 2.6 Sharing & collaboration
Reuse ui-kit `ShareModal` exactly like Drive (members, invitations, roles, copy link).
Two links exist per form, and the UI must keep them obviously distinct:
- **Edit link** (`/forms/{id}/edit`): governed by accesses (owner/admin/editor/reader).
- **Respond link** (`/f/{slug}`): governed by `response_reach`. Shown in a dedicated **"Send"** modal
  (copy link, embed `<iframe>` snippet, QR code (P2), email to invitees (P2)).

### 2.7 Suite integration
| Feature | Phase |
|---|---|
| OIDC login (Keycloak / ProConnect) via django-lasuite; silent login | P1 |
| LaGaufre app switcher, UserMenu, LanguagePicker, HelpMenu, release notes | P1 |
| Drive: linked responses spreadsheet; Drive file picker (SDK) to choose a folder | P1 |
| Drive: file-upload answers stored in Forms' own S3 (copy to Drive folder optional) | P2 / P3 |
| Find: index forms (title, description, question titles) for cross-app search | P3 |
| DeployCenter entitlements backend (`can_access`, `can_create_public_form`) | P3 |
| Metrics endpoint for DeployCenter (API-key protected, like Drive) | P3 |
| Docs: embed a form in a document (iframe/embed block) | P3 |
| **People**: restrict respondents to one or more **teams** (in addition to email allow-lists), using the `User.teams` hook | P2 |
| **Forms external API** (OIDC resource server, `external_api/v1.0/forms/…`, read forms & responses), registered in Menshen's La Suite reference doc as `forms:form:*` / `forms:response:*` scopes | P2 |
| **Calendars**: for registration forms, attach an `.ics` invite to the confirmation/receipt email, or (P3) add the event in Calendars via Menshen | P2 (.ics) / P3 |
| **Docs**: "Create a document from this response" and "Write summary report to Docs" via Menshen | P3 |
| **Bureaublad**: dashboard widget "My forms / new responses" consuming the Forms external API | P3 |
| **Meet**: live quick polls during a call, results shown in real time | P4 |

### 2.8 Respondent convenience & data quality
| Feature | Phase |
|---|---|
| **Pre-filled links**: author fills the form in "Get pre-filled link" mode → URL with `?p.<question_key>=value`; respondents can still change the values | P2 |
| **Hidden fields**: author-declared keys (e.g. `source`, `campaign`) captured from the URL (`?h.source=newsletter`), stored with the response, shown as columns in table/exports/Drive sheet | P2 |
| **Option quotas + waitlist**: max responses per choice option ("Workshop A — 20 places"); full options shown disabled with "Full" or, if waitlist is enabled, accepted as *waitlisted*; author sees remaining places; freeing a place (deleted response) promotes the first waitlisted person and emails them | P2 |
| **Save & continue later** (server-side drafts) for signed-in respondents; "Resume" banner on return; drafts expire after 30 days | P2 |
| **Identity autofill**: short-text/email questions can be bound to an OIDC claim (full name, email, organisation name / SIRET when the IdP provides it); locked or editable per question | P2 |
| **Unique answer** constraint on a question (e.g. "one registration per email address"), checked at submit even for anonymous forms | P2 |
| **Email verification** for respondent-typed addresses (`collect_email=input_verified`): respondent receives a code/link; only then is the response submitted and a receipt sent. Makes receipts to non-signed-in respondents safe (resolves Q6) | P2 |
| **Version history**: list of published versions with author/date, preview any version, "Restore as draft" | P2 |
| **PDF**: print/download one response, the summary, or a **blank printable form** (for paper collection) | P2 |

### 2.8b Anonymous & recurring evaluations (course feedback)
| Feature | Phase |
|---|---|
| **Anonymous responses on sign-in forms** ("Don't record who responded"): sign-in proves eligibility and enforces one response, but the response stores no user, email or timestamp finer than the day; the one-response check uses a keyed hash in a separate table. Shown to respondents as "Your answers are anonymous: the author can't see who you are." | **P2a** |
| **Minimum responses before results**: text answers (and optionally all results) stay hidden to viewers until N responses (default 5) — avoids identifying students in small groups | P2a |
| **Number totals** in the summary (sum, mean, min/max), e.g. "47 people incl. guests" for a BBQ | P2a (with the number type) |
| **Batch copy**: from a form or template, paste/upload a list (title suffix, teacher email[, open/close dates]) → creates one copy per row, shares it with the teacher as Viewer, optionally schedules it | P2b |
| **Results report**: when a form closes (manually or by schedule), Viewers get an email with the summary and a PDF; also "Send results now" | P2b |
| **Reminder email** to registrants before an event date (registration forms with `calendar_event`) | P3 |
| **Compare copies**: forms created from the same template/batch can be viewed side by side (means per question per copy, trend per term) | P3 |

### 2.9 Response handling (lightweight case management)
| Feature | Phase |
|---|---|
| Response **status** workflow: *New → In review → Done* (+ *Rejected*), configurable labels per form | P3 |
| **Assign** a response to a collaborator (assignee gets an email), filter "Assigned to me" | P3 |
| **Internal notes** on a response (visible to collaborators only, never to the respondent) | P3 |
| Status & assignee as columns in table, exports and Drive sheet | P3 |
| **Completion analytics**: views → started → submitted, drop-off per section, median completion time — aggregated daily counters only, no per-person tracking | P3 |

### 2.10 Organisation, migration & editor ergonomics
| Feature | Phase |
|---|---|
| **Organisation templates & defaults** (default privacy notice, logo/header, org-wide shared templates), scoped by the organisation claim | P3 |
| **Import from Google Forms** (via Google Forms API JSON / Takeout) and **Framaforms**; **import/export form definition as JSON** (own documented schema) | P3 (JSON in P2) |
| **Undo / redo** in the editor (client-side command stack, incl. delete/reorder) | P2 |
| **Keyboard shortcuts** (add question, duplicate, move up/down, toggle required, `?` help overlay) | P2 |

## 3. Question types

| Type key | Label | Respondent widget | ui-kit component | Phase |
|---|---|---|---|---|
| `short_text` | Short answer | single-line input; validation: email/url/number/length/regex | `Input` | P1 |
| `long_text` | Paragraph | textarea, optional max length | `TextArea` (`charCounter`) | P1 |
| `single_choice` | Multiple choice | radios, optional "Other" | `RadioGroup`/`Radio` | P1 |
| `multiple_choice` | Checkboxes | checkboxes, min/max selections | `CheckboxGroup`/`Checkbox` | P1 |
| `dropdown` | Dropdown | select (searchable when > 10 options) | `Select` | P1 |
| `linear_scale` | Linear scale | 0/1…N radio row with min/max labels | **to build** (`LinearScale`) | P1 |
| `date` | Date | date picker | `DatePicker` | P1 |
| `email` | Email | input type=email (shortcut for validated short_text) | `Input` | P1 |
| `number` | Number | text input with `inputMode="decimal"` (comma accepted in fr/nl), config min/max/step/decimals; summary: total, mean, min, max + histogram | `Input` | done |
| `time` | Time | native `<input type="time">`, 24h `HH:MM`, optional earliest/latest | native (a `TimeField` can come later) | done |
| `rating` | Rating | 3–10 stars (radio group, clearable when optional); hearts not built | custom radios | done |
| `file_upload` | File upload | dropzone, types & size & count limits | `FileUploader` | P2 |
| `choice_grid` | Multiple-choice grid | rows × columns radios (mobile: stacked per row) | **to build** (`ChoiceGrid`) | P2 |
| `checkbox_grid` | Checkbox grid | rows × columns checkboxes | **to build** (`ChoiceGrid multi`) | P2 |
| `consent` | Consent | single required checkbox with the consent text; stores timestamp + hash of the exact text shown | `Checkbox` | P2 |
| `text_block` | Title & description (no answer) | static text | — | P1 |
| `image` | Image (no answer) | static image + caption | — | P2 |
| `page_break` | Page break | starts a new page with optional title; can have a condition | — | P2 |

Each type is described by a **JSON config schema** (see 03-data-model) validated server-side with
pydantic, so adding a type = one pydantic model + one editor component + one respondent component
+ one summary renderer + one export formatter. That "type registry" is the core extensibility point,
on both backend (`core/questions/registry.py`) and frontend (`features/questions/registry.ts`).

## 4. Key user stories (P1 acceptance)

1. *As an author*, I click **+ New form**, land in the editor with an untitled form and one empty
   multiple-choice question, type a title, add 5 questions, click **Publish**, click **Send**, copy
   the link. ≤ 60 s for a practised user.
2. *As an anonymous respondent* on a phone, I open the link, fill required fields, see inline
   errors for invalid ones, submit, and see the confirmation message. Page passes RGAA/WCAG AA.
3. *As an author*, I receive an email "New response to *Team lunch*" with the answers inline
   (truncated) and a button "View response". I can switch this off per form.
4. *As an author*, in **Responses → Spreadsheet in Drive**, I click **Create spreadsheet**; a file
   `Team lunch (responses).xlsx` appears in Drive under *My files/Forms/*. Each new response appears
   in it within ~1 minute. Clicking the link opens it in Drive.
5. *As a respondent with a verified identity*, I tick "Send me a copy" (or it's forced by the
   author) and receive an email with my answers.
6. *As an author*, I edit a question after 20 responses; the editor warns "Changes will apply to new
   responses; existing answers are kept". After **Publish changes**, the summary shows old and new
   questions correctly and the Drive sheet gains the new column (removed questions keep their
   column at the end, marked "(deleted)").
7. *As an author*, I share the form with a colleague as **Reader**: they can see responses but not
   edit questions; as **Editor** they can edit questions and settings but not delete the form or
   change sharing.

## 4b. Reference scenarios (used to validate every phase)

**A. Summer BBQ signup** (one organiser, ~60 colleagues, public or signed-in link)
Name (autofill), "Are you coming?", "How many guests?" (number → total in summary), dietary needs
(checkboxes + Other), "I'll bring…" (choice with places per option: salads 5, desserts 5, drinks 10,
waitlist off), consent. Organiser gets an email per signup, the list in a Drive sheet for catering,
respondents get a copy with an `.ics`, can edit their answer if plans change, and get a reminder
the day before (P3).

**B. Course feedback** (an education coordinator, 30 courses × 100–200 students each)
The coordinator builds one feedback form (rating grid: clarity / pace / materials; overall scale
1–5; "What should change?" text), marks it **anonymous** with a **5-response minimum**, and uses
**batch copy** with a list of courses + teacher emails and an end-of-term close date. Each teacher
is a Viewer of their own copy only; students sign in (one response each, identity not stored);
when the copy closes, the teacher receives the **results report** (means, distributions, text
answers). The coordinator later uses **compare copies** for cross-course stats (P3).

## 5. Non-goals (explicitly)
- No payment collection, no e-signature.
- No proprietary-format lock-in: exports are always CSV + XLSX + ODS.
- No third-party analytics on the respondent page (PostHog only on authenticated authoring pages,
  and only if configured).
- No AI features in P1–P2 (possible later: "generate form from description", "summarise text answers").
