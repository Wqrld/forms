# 09 — Roadmap, task breakdown, open questions

Estimates assume 1–2 developers familiar with Drive's codebase. "w" = week.

## Milestone 0 — Scaffolding incl. Kubernetes/Helm (≈2 w)
- [ ] `git init` the `forms/` repo; copy Drive's top-level files (Makefile, Dockerfile, compose,
      bin/, env.d/, gitlint/, renovate, CI workflows, CHANGELOG/CONTRIBUTING/SECURITY/LICENSE).
- [ ] Backend skeleton: `forms_project` settings (Drive's class hierarchy minus WOPI/ltree/SDK relay),
      `core` app with `BaseModel`, `User`, OIDC backend, `ConfigView`, admin, dockerflow, Celery app.
- [ ] Keycloak realm `forms` + client; ports 87xx; `make bootstrap` green.
- [ ] Frontend skeleton: Next.js app `apps/forms` on `@gouvfr-lasuite/ui-components` 1.x,
      `cunningham.ts` + `build-theme`, `_app.tsx` providers, `fetchAPI`, `Auth`, `ConfigProvider`,
      i18n, layouts (Simple/Explorer), Header (logo, Gaufre, UserMenu, LanguagePicker), 401/403,
      home Hero, nginx conf with try_files mapping.
- [ ] Logo/favicons (design task).
- [ ] CI: lint, tests, build, e2e login spec.
- [ ] **Kubernetes from day 1** ([11](11-kubernetes-helm.md)): `src/helm/forms` chart (copied from
      Drive, WOPI removed, respond ingress, two celery worker pools, beat singleton), helmfile with
      `dev-backend`, `bin/start-kind.sh` + `bin/Tiltfile`, CI: helmfile lint, kind install + smoke
      test, chart release to GitHub Pages, Docker Hub images; `docs/installation/kubernetes.md`.

## Milestone 1 — Author & respond (≈4 w) → internal alpha
- [ ] Models: Form, Question, FormVersion, Response, FormAccess, Invitation, LinkTrace, Favorite.
- [ ] Question type registry (backend pydantic configs, answer validators, text renderers,
      aggregators, exporters) for P1 types: short_text, long_text, single_choice, multiple_choice,
      dropdown, linear_scale, date, email, text_block.
- [ ] Authoring API (forms CRUD, trash, duplicate, questions CRUD/reorder, publish/discard,
      `If-Match` concurrency), accesses/invitations (copied from Drive), users search.
- [ ] Public API (`/public/forms/{slug}/` read & submit) with throttles, honeypot, reach checks.
- [ ] Frontend: explorer (lists, grid, context menu, right panel, trash, search), editor (cards,
      outline, SortableList, type selector, autosave, publish), preview, respond page, confirmation,
      Share modal, Send modal (link + embed).
- [ ] Responses: summary (charts), table, individual, delete, CSV/XLSX/ODS export.
- [ ] Settings tab (P1 settings).
- [ ] Demo command with realistic forms & responses.

## Milestone 2 — Notifications & Drive sheet (≈3 w, partly parallel) → beta  ★ user requirements
- [ ] MJML templates + `make mails-build`; Celery `mail` queue; `EmailDelivery`; subscriptions API +
      🔔 popover; response notification (with burst coalescing); respondent receipt
      (verified_only); invitation; export_ready; drive_sync_failed; unsubscribe link.
- [ ] **Drive upstream PR**: `PUT items/{id}/content/` + external API action + tests + docs
      (start in week 1 of M1 — the review cycle is the critical path).
- [ ] Menshen: configure the forms → drive rule + `action:forms-sync-responses`; add Menshen to
      the `run-with-drive` dev profile; propose `update-content` in Menshen's La Suite reference doc.
- [ ] Forms: `DriveConnection` (offline_access consent flow, encrypted storage, refresh with lock),
      `DriveClient` (modes `menshen` / `direct`, via `menshen_client`), workbook builder (xlsx + ods), `DriveSpreadsheetLink` create/sync/unlink,
      debounce + beat safety net, status card UI, folder default "My files › Forms".
- [ ] `make run-with-drive` dev profile; end-to-end Playwright scenario across both apps.
- [ ] Docs: `docs/drive-integration.md` (operator setup for both apps & IdP).

## Milestone 3 — v0.2 (≈7 w, split in two releases)

**v0.2a — structure & sharing (≈4 w)**
Includes, for the course-feedback scenario: **anonymous responses on sign-in forms**, **minimum
responses before results**, **choice grids** and the **number** type with totals (BBQ guests).
**Pages + conditional questions/pages** ([10](10-pages-and-conditions.md)), file upload (with malware detection), time/number/rating/grid
types, schedule open/close + max responses, edit after submit, restricted respondent allow-list +
invitations, **respondent teams (People)**, daily digest, templates gallery, organisation logo & header
image, retention job, captcha backend, QR code, Drive "choose folder" via SDK picker, response
filters, zip of uploads.

**v0.2b — registration & data quality (≈3.5 w)**
- [ ] Question `key` + **pre-filled links** + **hidden fields** (columns in table/exports/Drive sheet).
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
M0 ──► M1 (models/API) ──► M1 (editor/respond UI) ──► alpha
          │
          └─► Drive upstream PR (review/merge/release) ──► M2 Drive sheet ──► beta
M1 (submit pipeline) ──► M2 emails ───────────────────────────────────────┘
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
| Q10 | How does Drive validate Menshen-issued tokens in production: introspection at Menshen, JWT verification via Menshen's JWKS, or both? Is any Drive deployment already wired to Menshen? (Drive's code has no Menshen reference today.) | Ask the Menshen/Drive maintainers; fall back to `DRIVE_AUTH_MODE=direct` |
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
