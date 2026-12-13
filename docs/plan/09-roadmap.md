# 09 — Roadmap, task breakdown, open questions

Estimates assume 1–2 developers familiar with Drive's codebase. "w" = week.

## Current status (2026-12-10) — read this first in a new session

**Done & committed on `main`:** M0 backend/dev stack/frontend skeleton/mail pipeline; M1 backend
models + question registry, forms & questions authoring API, public respond API, responses API
(list/detail/delete/summary/CSV·XLSX·ODS export), accesses + invitations (Celery email) + users
search. Backend tests green (full suite not rerun after chunk 3), ruff + pylint 10/10.
**M1 frontend MVP** (type-checked, linted, unit-tested — **not yet run in a browser nor built**):
design tokens (`src/styles/_tokens.scss`, `@use "@/styles/tokens" as t;`), forms API hooks
(`src/features/forms/api/`), explorer `/forms`, `FormLayout` (title, tabs, Publish, copy link),
editor `/forms/[id]/edit` (`src/features/editor/`), respond page `/f/[slug]`
(`src/features/respond/`), responses tab `/forms/[id]/responses` (summary, table, detail panel,
export; `src/features/responses/`). API errors are drf-standardized-errors bodies
(`{errors: [{code, attr}]}`).

**"Everyday basics" progress (2026-12-10):** `number`, `rating` and `time` question types are done
(backend registry + migration 0012, editor, respond page, summary with sum/mean/min/max, exports,
demo data, e2e `everyday-types.spec.ts`). Schedule open/close + max responses are done (live
settings, computed `response_state`, Settings fields, status badges, respond states, e2e
`schedule-and-limit.spec.ts`). Responses tab **Individual view** done (Summary │ Table │ Individual, "3 of 132" newer/older
navigation, table row click opens it; print/PDF still P2). Next: pages & conditions (doc 10).

**Next up (in order):**
1. **End-to-end check of the MVP in a browser** (build → publish → respond → see answers).
   *Done 2026-12-07:* the 17 chromium Playwright specs pass (`make run-tests-e2e -- --project
   chromium`; set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to an installed chrome-headless-shell if
   `playwright install` hangs); the only app bug found was CORS rejecting `If-Match` (editor writes).
   Visual pass against the mockup done the same day (properties panel column, badges, Select clear
   buttons, modal stacking, search inputs). Known leftovers: header is ui-kit's 48px one (prototype
   64px, Help/account/theme), Send is not brand-coloured. Dev login with demo data: `forms`/`forms`
   (`make demo` asks to confirm the flush).
2. ~~Share modal~~ (done: `src/features/share/`, ui-components `ShareModal` on the accesses/
   invitations/users-search API, plus the collaborators-link reach/role settings); ~~Send modal~~ (done: `src/features/send/`, respond link + iframe embed snippet);
   ~~demo command with realistic forms & responses~~ (done: `demo/defaults.py` blueprints,
   `create_demo`); ~~charts~~ (done: `features/responses/components/charts/`, in-house
   HTML/CSS charts; no responses-over-time chart, the summary API has no timestamps).
3. Small gaps found while building the modals: ~~`POST /forms/{id}/regenerate-slug/` (+ "Reset
   link" in Send)~~ (done, throttled 5/min per user, `THROTTLE_REGENERATE_SLUG`); ~~edit-link
   configuration endpoint (`link_reach`/`link_role`, + Share modal settings)~~ (done); ~~respond page
   `?embed=1` mode~~ (done: footer hidden, transparent compact layout); ~~framing of `/f/*`~~
   (done: `conf/default.conf` sends `X-Frame-Options: DENY` + `frame-ancestors 'none'` everywhere
   but `/f/`, which gets `frame-ancestors *`; the `next dev` server mirrors this in
   `next.config.ts`, untested); ~~responses delete-all + `summary/{qid}/texts/`~~ (done: backend,
   plus the Responses "⋮" menu → "Delete all responses" and a "See all N answers" modal with
   search on text summary cards, `QuestionTextsModal`).
4. **Unfinished M0 leftovers:** Helm chart `src/helm/forms`, `helmfile`, `env.d/dev`,
   `bin/start-kind.sh`, `bin/Tiltfile`, `.github/workflows/helm.yml` and
   `docs/installation/kubernetes.md` are written and statically validated (helm lint, template,
   kubeconform, helmfile lint, actionlint) but **never installed on a cluster** (no kind here):
   still to do are the kind install smoke test in CI (decided against for now, 2026-12-13; Drive has
   none either), the Menshen/Drive env in the chart. The release workflow (GitHub Pages, as Drive)
   is done: `release-helm-chart.yaml`, needs the `gh-pages` branch and Pages enabled in the repo. Logo design remains.
   *Deferred to a later version by the user (2026-12-04).*
4b. **Security review** (done read-only 2026-12-07; no critical issue, no authz bypass). Fixes
   **done 2026-12-08** (`core/tests/security/`, `test_api_public_forms_{abuse,limits,limit_one}.py`):
   - [x] `REST_FRAMEWORK["NUM_PROXIES"]` from `DJANGO_NUM_PROXIES` — today `X-Forwarded-For` spoofing
         gives a fresh per-IP submit bucket each request (Helm already sets the env var).
   - [x] Enforce `FORMS_ALLOW_PUBLIC_RESPONSES` on `response_reach`; `FORMS_MAX_RESPONSES_PER_FORM`
         cap in `_create_response` (under the lock); `Form.is_blocked` (doc 08).
   - [x] Size limits: `DATA_UPLOAD_MAX_MEMORY_SIZE`≈1 MB enforced for JSON bodies, cap answer keys,
         `max_length` on settings strings and question title/description; guard JSON depth in `has_nul`.
   - [x] Choice `parse_answer`: type-check before set lookups (unauthenticated 500 today).
   - [x] Sentry `before_send` scrubbing request bodies / answers.
   - [x] `limit_one_response`: re-check inside the submit lock; anonymous fingerprint cookie or
         document "signed-in only".
   - [x] Closed restricted form: don't return the schema to non-invited users.
   - [x] Per-form submit throttle: only count valid slugs, after the per-IP throttle.
   - [x] Mail subjects: collapse whitespace (newline in title → `BadHeaderError` aborts the task).
   - [x] Confirm `returnTo` validation on `authenticate/` (mozilla-django-oidc `get_next_url` checks
         host + scheme); `X-Robots-Tag: noindex` on `/f/`;
         invitation throttle; consider HSTS > 60 s in Production.
5. ~~**Dutch translations are partial**~~ (done 2026-12-10): `nl` frontend is complete (same keys as
   `en`/`fr`), and the backend `.po` files (emails, API errors, admin) are filled for `nl_NL` and `fr_FR`.
5b. ~~**Gaufre**~~ (done 2026-12-13): configured like Docs through the `waffle` key of the theme
   customization JSON (`apiUrl`/`widgetPath` or static `data.services`); hidden when unset, no
   `*.gouv.fr` URL in the code. `FRONTEND_HIDE_GAUFRE` still forces it off.
6. **Milestone 2 (agreed order 2026-12-07):** emails (in progress, see checklist below) → pulled
   forward by the user: ~~**QR code** tab in Send (PNG/SVG)~~ (done) → ~~editor **preview**~~ (done: `/forms/<id>/preview`, no API submit) → ~~**pre-filled
   links + hidden fields**~~ (done: question `key`, "Get pre-filled link" from the ⋯ menu, hidden fields in
   Settings, columns in table/detail/exports) → Drive
   sheet with the fake `DriveClient` (*done 2026-12-10*: models, `core/drive/`, API, tasks, beat
   safety net, failure mail, `DRIVE_AUTH_MODE=fake` in dev, and the status card in the Responses
   tab, `src/features/drive/` (connect / create modal / Open in Drive / Sync now / Unlink, polls
   while syncing); checked in the browser with the worker; `direct` client with token refresh, OIDC
   `offline_access` consent flow (`/drive/connect/` → `/drive/callback/`, `?drive_error=` toasts),
   e2e spec `drive-spreadsheet.spec.ts`. **Still open for Drive:** the upstream Drive PR
   (`PUT items/{id}/content/`), `make run-with-drive`, `docs/drive-integration.md`, "Choose a folder…"
   (SDK picker, v0.2a), hidden-field columns are already in the sheet) → ~~remaining M1 polish~~ (done 2026-12-10: explorer grid + info panel, editor outline with
   scroll-spy and drag / Alt+arrows reorder).
   **Next:** v0.2a.1 (pages + conditions, doc 10).

**Decisions taken during implementation** (already reflected in the docs below or in code):
- Responses are visible/exportable only through an **explicit** access (user/team), never through
  the edit link role (doc 03 §3).
- `PATCH` on a form requires `If-Match` (412 `draft_conflict` / 428 when missing); `accepting_responses`
  only changes via `toggle-accepting/`.
- Submissions are validated against the current version; a stale `version` → 409 `version_outdated`.
- Exports are synchronous up to `FORMS_EXPORT_ASYNC_THRESHOLD` (5 000) responses; above, a Celery task
  writes the file to storage and mails the requester (`export_ready`); download is an authenticated
  API stream, files expire after 24 h.
- Drive will be developed against a **fake `DriveClient` mode** (writes the workbook to Garage/local
  storage, returns a fake file id) so M2 doesn't wait for the upstream Drive PR.

**Dev environment notes:** Docker is rootless on the main dev machine → prefix `DOCKER_USER=0:0`
(and `USER_ID=0` for `bin/*`). `make lint-pylint` diffs against `origin/main` (no remote yet) → run
`bin/compose run --rm --no-deps app-dev pylint core forms_project demo e2e` instead.

## Milestone 0 — Scaffolding incl. Kubernetes/Helm (≈2 w)
- [x] `git init` the `forms/` repo; copy Drive's top-level files (Makefile, Dockerfile, compose,
      bin/, env.d/, gitlint/, renovate, CI workflows, CHANGELOG/CONTRIBUTING/SECURITY/LICENSE).
- [x] Backend skeleton: `forms_project` settings (Drive's class hierarchy minus WOPI/ltree/SDK relay),
      `core` app with `BaseModel`, `User`, OIDC backend, `ConfigView`, admin, dockerflow, Celery app.
- [x] Keycloak realm `forms` + client; ports 87xx; `make bootstrap` green.
- [x] Frontend skeleton: Next.js app `apps/forms` on `@gouvfr-lasuite/ui-components` 1.x,
      `cunningham.ts` + `build-theme`, `_app.tsx` providers, `fetchAPI`, `Auth`, `ConfigProvider`,
      i18n, layouts (Simple/Explorer), Header (logo, Gaufre, UserMenu, LanguagePicker), 401/403,
      home Hero, nginx conf with try_files mapping.
- [ ] Logo/favicons (design task). *(neutral placeholder SVG in place)*
- [x] CI: lint, tests, build, e2e login spec (`.github/workflows/`: `forms.yml`, `forms-frontend.yml`;
  `images.yml` publishes `ghcr.io/<owner>/forms-backend` and `forms-frontend` to GHCR on main/tags).
- [ ] **Kubernetes from day 1** ([11](11-kubernetes-helm.md)):
  - [x] `src/helm/forms` chart (copied from Drive; WOPI, media and PostHog templates removed, optional
        respond ingress, one celery worker pool `-Q celery,mail`, beat singleton, migrate Helm hook,
        read-only root filesystem), README generated
  - [x] helmfile with `dev-backend`, `env.d/dev`, `bin/start-kind.sh` + `bin/Tiltfile` (written from
        Drive's, helmfile lint + template + kubeconform pass; kind/Tilt not run)
  - [x] CI `helm.yml`: helm lint, template + kubeconform, helmfile lint, README check
  - [x] `docs/installation/kubernetes.md`
  - [ ] CI kind install + smoke test; chart release to GitHub Pages (`release-helm-chart.yaml`);
        run the dev loop on a real kind cluster

## Milestone 1 — Author & respond (≈4 w) → internal alpha
- [x] Models: Form, Question, FormVersion, Response, FormAccess, Invitation, LinkTrace, Favorite.
- [x] Question type registry (backend pydantic configs, answer validators, text renderers,
      aggregators, exporters) for P1 types: short_text, long_text, single_choice, multiple_choice,
      dropdown, linear_scale, date, email, text_block.
- [x] Authoring API (forms CRUD, trash, duplicate, questions CRUD/reorder, publish/discard,
      `If-Match` concurrency), accesses/invitations (copied from Drive), users search.
- [x] Public API (`/public/forms/{slug}/` read & submit) with throttles, honeypot, reach checks.
- [x] Frontend: explorer (lists, grid, context menu, right panel, trash, search), editor (cards,
      outline, SortableList, type selector, autosave, publish), preview, respond page, confirmation,
      Share modal, Send modal (link + embed). *(MVP done: list + scopes + row menu, editor with
      gutter/drag/properties/autosave/publish, respond page + confirmation, Share & Send modals;
      trash view (`/forms?scope=trash`, 30-day retention hard-coded in the frontend) and title search;
      outline with scroll-spy and reorder; explorer grid view and right info panel done)*
- [x] Responses: summary (charts), table, individual, delete, CSV/XLSX/ODS export. *(charts: bars,
      histogram, date list; delete-all, "see all answers" modal, table search + period filter)*
- [ ] Settings tab (P1 settings). *(MVP done for the existing `FormSettings` fields; ~~open/close dates, max responses~~ done, anonymous mode, notifications pending)*
- [x] Demo command with realistic forms & responses (fresh database only, not idempotent).

## Milestone 2 — Notifications & Drive sheet (≈3 w, partly parallel) → beta  ★ user requirements
- [x] MJML templates + `make mails-build`; Celery `mail` queue; `EmailDelivery`; subscriptions API +
      🔔 popover; response notification (with burst coalescing); respondent receipt
      (verified_only); invitation; export_ready; drive_sync_failed; daily digest; unsubscribe link.
      *(done 2026-12-07: models, `notifications/me/` API, `mail` queue, response notification +
      burst summary mails, signed unsubscribe API + List-Unsubscribe, respondent receipt
      (+ opt-in checkbox), 🔔 popover, unsubscribe page; export_ready done 2026-12-10 (async exports); daily digest done 2026-12-10)*
- **Drive upstream PR**: `PUT items/{id}/content/` + external API action + tests + docs
  (**start in Milestone 0**, before M1 models — the review cycle is the critical path).
- [ ] Menshen: configure the forms → drive rule + `action:forms-sync-responses`; add Menshen to
      the `run-with-drive` dev profile; propose `update-content` in Menshen's La Suite reference doc.
      **Deferred to v0.2b.** M2 ships with `DRIVE_AUTH_MODE=direct` (offline refresh token sent
      directly to Drive). Menshen token exchange is added later as a safer, suite-standard path.
- [ ] Forms: `DriveConnection` (offline_access consent flow, encrypted storage, refresh with lock),
      `DriveClient` (`direct` mode for M2, `menshen` mode added in v0.2b), workbook builder (xlsx + ods), `DriveSpreadsheetLink` create/sync/unlink,
      debounce + beat safety net, status card UI, folder default "My files › Forms".
- [ ] `make run-with-drive` dev profile; end-to-end Playwright scenario across both apps.
- [ ] Docs: `docs/drive-integration.md` (operator setup for both apps & IdP).

## Milestone 3 — v0.2 (≈8 w, split in three releases)

**v0.2a.1 — structure & pages (≈3 w)**
Pages + conditional questions ([10](10-pages-and-conditions.md)), anonymous responses on sign-in
forms, minimum responses before results, choice grids, number type with totals, file upload
(with malware detection), time/rating types, schedule open/close + max responses, edit after
submit, templates gallery, organisation logo & header image, **response retention** (delete after
N days or on a chosen date, see 08 §Retention), captcha backend,
QR code, Drive "choose folder" via SDK picker, response filters, zip of uploads.

**v0.2a.2 — sharing & teams (≈2 w)**
Restricted respondent allow-list + invitations, **respondent teams (People)**, daily digest.

**v0.2b — registration & data quality (≈3 w)**
- [x] Question `key` + **pre-filled links** + **hidden fields** (columns in table/exports; Drive sheet still to do).
- [ ] **Option quotas + waitlist** (counters in submit transaction, promotion on delete, emails).
- [ ] **Server-side drafts** (save & continue later).
- [ ] **Identity autofill** from OIDC claims (+ locked mode).
- [ ] **Unique answers** (`ResponseUniqueValue`).
- [ ] **Consent** question type.
- [ ] **Email verification** for typed addresses (`input_verified`) → receipts to verified typed emails.
- [ ] **Version history** (list, preview, restore as draft).
- [ ] **PDF** (blank form, one response, summary) with WeasyPrint.
- [ ] `.ics` attachment for registration forms (Calendars-compatible).
- [ ] **Form definition JSON** import/export.
- [ ] Editor **undo/redo** + **keyboard shortcuts**.
- [ ] **Forms external API** (resource server) + Menshen reference-doc entry (`form`, `form-response`).
- [ ] **Batch copy** (list of courses + teacher emails → shared, scheduled copies) and **results
      report** email/PDF to viewers on close (course-feedback scenario).

## Milestone 4 — later (next big features named explicitly)
- **Response triage**: statuses, assignment, internal notes, filters (case-management light). ★
- **Import from Google Forms & Framaforms** (mapped onto the definition JSON, with import report). ★
- Completion analytics (aggregated funnel & drop-off).
- **Compare copies** of a batch/template (cross-course stats), event **reminder emails** (BBQ).
- Organisation templates & defaults (organisation claim).
- Suite: Docs "create document from response" / "summary report", Calendars event creation via
  Menshen, Bureaublad widget, Find indexing, DeployCenter entitlements + metrics, Docs embed block.
- Quiz mode, rule-based emails, webhooks, real-time co-editing (y-provider like Docs), preserve user
  sheets in Drive workbook, multilingual forms, AI-assisted form generation.
- Exploratory (P4): live polls in Meet.
- Hardening for the public release (HPA, NetworkPolicy, ServiceMonitor defaults); the chart itself ships from M0.

## Critical path
```
M0 ──► Drive upstream PR (review/merge/release)  ← started in M0
 │
 ├─► M1 (models/API) ──► M1 (editor/respond UI) ──► alpha
 │
 └─► M1 (submit pipeline) ──► M2 emails ──────────┐
                                                   │
Drive PR merged ──► M2 Drive sheet ──► beta ◄──────┘
```
If the Drive PR is delayed: ship M2 with **"Create spreadsheet snapshot"** (create a new file via
the already-available `children` + `upload-ended` API, user-triggered) as a stop-gap, and switch
to live sync once Drive releases the `content` action.

## Open questions (need a decision from product/ops)
| # | Question | Default assumption |
|---|---|---|
| Q1 | Does the production IdP (ProConnect / org Keycloak) allow `offline_access` refresh tokens for the Forms client? If not → option C (Drive app grants). | Keycloak yes; ProConnect must be verified early (M0). |
| Q2 | Does the Drive SDK picker support selecting a folder? | Use default "Forms" folder in P1; picker in P2 (add folder mode upstream if needed). |
| Q3 | Default spreadsheet format: XLSX (best preview in Drive) or ODS (public-sector open-standard preference)? | XLSX default, ODS selectable; operator setting `DRIVE_SHEET_DEFAULT_FORMAT`. |
| Q4 | Should *reader/viewer* role see responses (personal data)? | Yes, with clear role description; revisit with a DPO. |
| Q5 | Are anonymous public forms allowed on every deployment? | Yes, operator switch `FORMS_ALLOW_PUBLIC_RESPONSES`. |
| Q6 | Respondent receipts to unverified addresses? | No in P1 (`verified_only`); from v0.2b, typed addresses can be verified by email code (`input_verified`) and then receive receipts. Raw unverified receipts stay off. |
| Q7 | Domain for respond links (same host or e.g. `forms.example/f/…` vs `f.example/…`)? | Same host. |
| Q8 | Repository home: `suitenumerique/forms`? Copyright holder in LICENSE? | MIT chosen (LICENSE added, holder "Forms contributors"; the project is an independent proposal to La Suite, not an official La Suite project); repo home open. |
| Q10 | How does Drive validate Menshen-issued tokens in production: introspection at Menshen, JWT verification via Menshen's JWKS, or both? Is any Drive deployment already wired to Menshen? (Drive's code has no Menshen reference today.) | Deferred to v0.2b. M2 uses `DRIVE_AUTH_MODE=direct`. |
| Q11 | Where do **teams** come from? Drive's `User.teams` is a stub returning `[]`. Options: an OIDC claim (e.g. `groups`), or the People app's API via Menshen. | Claim-based first (configurable claim name); People API later |
| Q12 | Which IdPs provide an **organisation** claim (name/SIRET) for autofill and org templates? ProConnect provides `siret`; Keycloak needs a mapper. | Configurable claim names; feature hidden when absent |
| Q13 | Google Forms import: via the Google Forms API (needs the user's Google OAuth consent) or from a user-uploaded export? | Upload of the Forms API JSON (no Google OAuth in Forms); document how to obtain it |
| Q9 | Should Drive changes on its update/malware flow set `ANALYZING` (file briefly unavailable) or keep READY during re-scan? | Decide with Drive maintainers. |

## Risks
| Risk | Impact | Mitigation |
|---|---|---|
| Drive PR not accepted / slow | No live sheet | Snapshot fallback; keep `DriveClient` content-update behind an interface; engage maintainers early with the issue from doc 06 §4 |
| IdP refuses offline tokens | No background sync | Option C design ready; snapshot fallback |
| Abuse of public forms (phishing/spam) | Reputation of the operator's domain | Report/block tools, password heuristics, captcha, operator switches |
| ui-components 1.x vs Drive's legacy ui-kit drift | Slight visual differences from Drive | Compare against Drive in review; contribute fixes upstream; both target the same tokens |
| Static export + many dynamic routes | nginx mapping errors | Generate nginx `try_files` map from the pages dir in CI; e2e covers every route |
| Editing published forms with responses | Data confusion | FormVersion snapshots + union columns + clear UI warnings |
