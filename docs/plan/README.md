# Forms — design & implementation plan

> **Independent proposal, not an official La Suite project.** Where these documents say "La Suite"
> conventions, they describe what we copy from the open-source La Suite apps so that Forms could be
> adopted by the suite; nothing here is endorsed by DINUM, ANCT or the La Suite team.

> Status: **planning** (no code yet). Target: a Google-Forms-like app that lives in the
> La Suite family next to Drive, Docs, Calendars, Meet… and looks and behaves like them.

Forms lets people build questionnaires, surveys, registrations and quizzes, share them via a
link (public, authenticated-only, or restricted), collect responses, and analyse them.
Two integration features are **hard requirements for v1**:

1. **Email on submission** — notify form owners/collaborators of new responses, and optionally
   send the respondent a copy of their answers.
2. **Live responses spreadsheet in Drive** — every form can be linked to a spreadsheet file
   (`.xlsx` / `.ods`) in the owner's Drive that Forms keeps up to date as responses arrive, and
   that can be opened with Drive's office editor (Collabora/OnlyOffice via WOPI).

## Plan documents

| # | Document | What's in it |
|---|----------|--------------|
| 01 | [Product spec](01-product-spec.md) | Personas, feature list, question types, scope per phase, user stories |
| 02 | [Architecture](02-architecture.md) | Repo layout, stack (cloned from Drive), services, dev ports, settings, CI |
| 03 | [Data model](03-data-model.md) | Django models, roles & abilities, versioning, response storage |
| 04 | [API](04-api.md) | REST endpoints, permissions, throttling, public respondent API |
| 05 | [Email notifications](05-email-notifications.md) | Notification types, Celery pipeline, MJML templates, anti-abuse |
| 06 | [Drive spreadsheet sync](06-drive-spreadsheet-sync.md) | Auth model, sync algorithm, **required upstream change in Drive** |
| 07 | [UI / UX design](07-ui-ux.md) | Screens with wireframes, ui-kit component mapping, components to build |
| 08 | [Security & privacy](08-security-privacy.md) | Anonymous access, spam, file uploads, GDPR, retention |
| 09 | [Roadmap](09-roadmap.md) | Milestones, task breakdown, open questions & risks |
| 10 | [Pages & conditions](10-pages-and-conditions.md) | Multi-page forms, "show only if" logic, editor UX, results impact |
| 11 | [Kubernetes & Helm](11-kubernetes-helm.md) | Helm chart from day 1 (Drive/Docs pattern), kind + Tilt, CI install test, chart release |

## Key decisions at a glance

| Topic | Decision | Why |
|---|---|---|
| Backend | Django 5.2 + DRF + `django-configurations` + `django-lasuite[all]`, uv, Celery/Redis, Postgres 16, S3 (Garage) | Identical to Drive → same ops, same helm patterns |
| Frontend | Next.js 15 **pages router, static export**, React 19, TanStack Query, react-hook-form, i18next | Identical to Drive |
| UI package | **`@gouvfr-lasuite/ui-components` 1.x** (+ `ui-tokens`) | Canonical successor of `ui-kit` + `cunningham-react` that Drive still uses; a new app should start on it |
| Look & feel | Drive shell: `MainLayout`, left panel with "+ New form", list in the center, right info panel; LaGaufre, UserMenu, LanguagePicker | "Matching the UI and setup of the other apps" |
| Form editing model | Autosaved **draft** + explicit **Publish** that freezes a `FormVersion` snapshot | Responses always reference the exact questions they answered; editing a live form is safe |
| Response storage | `Response.answers` JSONB keyed by stable question UUID + `ResponseFile` rows | Fast export, simple summaries, no EAV explosion |
| Roles | Reuse `lasuite.drf.models.choices.RoleChoices` (reader/editor/administrator/owner) and the Drive `get_abilities` pattern | Consistency with ShareModal & the rest of the suite |
| Who may respond | Separate `response_reach`: `public` / `authenticated` / `restricted` (invited emails) | Editing access ≠ answering access |
| Emails | Async via Celery, MJML templates in `src/mail` (Drive's pipeline) | Submission endpoint must stay fast & anonymous-safe |
| Drive sync | Forms is source of truth; debounced full regeneration of the workbook, pushed through Drive's **resource-server external API**. Auth: owner's stored **offline refresh token** → fresh user token → **Menshen** token exchange → short-lived, least-privilege Drive token | Owner is offline when responses arrive; one-way sync avoids merge conflicts; Menshen is the suite's standard for app-to-app calls |
| Drive upstream | Needs a **new external API action to replace a file's content** (today only create + `upload-ended` on `PENDING` exist) | See doc 06 — this is the main cross-repo dependency |
| Charts | Small in-house SVG bar/pie components using tokens (no chart lib in ui-kit) | Keeps bundle small, theme-consistent |
| Deployment | **Kubernetes + Helm chart from Milestone 0**, same layout as Drive/Docs (`src/helm/forms`, helmfile with `dev-backend`, kind + Tilt), installed and smoke-tested in CI, published to GitHub Pages | Day-1 k8s support; the chart can never lag behind the app |

## Sources surveyed

`drive/` (backend + frontend, the reference implementation), `ui-kit/` (component & token
inventory), and sibling apps `docs/`, `calendars/`, `meet/`, `people/`, `find/`, `hub/`,
`bureaublad/`, `st-deploycenter/` for public-page, throttling, indexing and entitlement patterns.
No existing forms/survey/poll functionality exists anywhere in the suite.
