# CLAUDE.md — working on Forms (a proposal for La Suite)

This repo is a **third-party proposal for a new La Suite app (Google-Forms-like)** — it is *not* an
official La Suite project. Never present it as one: no "La Suite Forms" product name in UI copy,
no government domains (`*.gouv.fr`) or official logos in examples, demo data or screenshots; use
`example.org`. Describing it as "built for / compatible with La Suite" is fine. Milestone 0 (incl. Helm/CI) and the
Milestone 1 backend are implemented; **the "Current status" section at the top of
`docs/plan/09-roadmap.md` says what is done and what comes next** — start there. Your job in a new
session is usually to implement the next step listed there, following the design docs, and to
update that section (and the checklists) when you finish.

## Read first (in this order)
1. `docs/plan/README.md` — index + key decisions table.
2. `docs/plan/09-roadmap.md` — milestones, task checklists, open questions (Q1–Q13), risks.
3. The doc for the area you're touching (01 spec, 02 architecture, 03 data model, 04 API,
   05 emails, 06 Drive sync, 07 UI/UX, 08 security, 10 pages & conditions, 11 Kubernetes/Helm).
4. `docs/mockup/index.html` — the clickable prototype is the **visual reference** for the UI
   (open it in a browser). Screens are also in `docs/assets/screenshots/`.

## Reference implementations (sibling folders, same parent directory `../`)
- `../drive` — **the template for everything**: backend (Django, `drive/settings.py`,
  `core/`), frontend (`src/frontend/apps/drive`, Next.js pages router, static export), Helm
  (`src/helm/drive`), Makefile, compose, CI workflows, gitlint, CHANGELOG format. When the plan says
  "as Drive", copy Drive's code/structure and adapt names (`drive` → `forms`, project package
  `forms_project`, tables `forms_*`).
- `../ui-kit` — design system. Use **`@gouvfr-lasuite/ui-components` 1.x** + `@gouvfr-lasuite/ui-tokens`
  (not the legacy `ui-kit`/`cunningham-react` packages Drive still uses).
- `../docs` — editor/document UX (outline, block gutter), public pages, throttling, Find indexer.
- `../menshen` — token exchange server used for Forms → Drive calls (see doc 06 §3).
- `../calendars`, `../meet`, `../find`, `../people`, `../st-deploycenter` — patterns referenced in
  the plan (signed links, throttles, indexing, teams, entitlements).

## Non-negotiable decisions (don't re-litigate without the user)
- Stack and structure identical to Drive; **Kubernetes/Helm from Milestone 0** (doc 11).
- **La Suite visual style**, not Google Forms: flat white surfaces, thin borders, 4px radius,
  the ui-kit **`default` theme** (La Suite's own theme, Hanken Grotesk, brand `#5E5CD0`) as the
  shipped default; DSFR/ANCT themes and Marianne are reserved for French State services and only
  selected at runtime via `FRONTEND_THEME` — never embedded or used in this repo's demos, neutral grey selection, brand blue only for primary actions; **no per-form colour
  themes**. Editor = Docs-like page with blocks + hover gutter (+ / drag) and a right properties
  panel. Editor previews use the respondent type scale (16px questions, 14px answers).
- Draft + **Publish** creating immutable `FormVersion` snapshots; answers keyed by stable
  question UUIDs in `Response.answers` JSONB.
- Editing access (roles via ShareModal) is separate from **who can respond** (`response_reach`).
- **Emails are sent via Celery**, never in the request. Respondent receipts only to verified
  addresses.
- **Drive sheet is one-way** (Forms is source of truth), debounced full rewrite; needs the
  upstream Drive `PUT items/{id}/content/` action and offline refresh token + Menshen exchange.
- **Conditions are "show if" on questions/pages** referring to earlier questions — not
  Google-style section jumps (doc 10).
- Anonymous mode on sign-in forms stores no identity (doc 03 "Anonymous mode").

## Conventions (from Drive)
- Commits: gitlint emoji style, e.g. `✨(backend) add form publish endpoint`,
  `🎨(frontend) …`, `✨(helm) …`, `📝(docs) …` — title lowercase after the scope.
- CHANGELOG: Keep a Changelog, `## [Unreleased]`, entries `- ✨(scope) message`.
- Backend: ruff (line length 100) + pylint; pytest with factory_boy; tests named
  `test_api_<resource>_<action>_<scenario>`; role × ability matrix tests for every action.
- Frontend: feature folders under `src/features/`, BEM-ish class names (`forms__…`), colours only
  through `var(--c--contextuals--…)` tokens, react-query hooks `useX` / `useMutationX`.
- Dev ports: block **87xx** (frontend 8700, backend 8701, nginx/keycloak 8702, mailcatcher 8703,
  postgres 8704, redis 8705, garage (S3) 8706) so Forms runs next to Drive/Docs.

## Working method
- Work in small verified chunks (one area at a time). If delegating, use **one Sonnet subagent at a
  time** with a tight scope — not parallel Opus agents (the usage limit is shared).
- After each chunk: run backend tests + ruff + pylint (and frontend lint/tsc/test/build), then
  commit it as one gitlint commit with a CHANGELOG entry.
- Docker is rootless on the main dev machine: the Makefile detects it and uses `DOCKER_USER=0:0`
  automatically (still prefix `USER_ID=0` for `bin/*`, and `DOCKER_USER=0:0` for raw `docker compose`). Stop the stack (`make stop`) when done.

## Keeping the design in sync
- If implementation forces a design change, update the relevant `docs/plan/*.md` in the same PR.
- After UI changes to the prototype, regenerate screenshots: `python3 docs/mockup/screenshots.py`
  (needs Python Playwright + Chromium).
- The prototype is also published as a private claude.ai artifact
  (https://claude.ai/artifact/LathGFBBBy9Xh9ETGYoRDf); the file in this repo is the source of truth.
  To update the published page from a new session, publish `docs/mockup/index.html` with that URL.
- `docs/mockup/index.html` is a page *fragment* (no `<html>/<head>`) because the artifact publisher
  adds the skeleton; it also renders fine when opened directly in a browser.
