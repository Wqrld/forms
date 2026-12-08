<p align="center">
  <img alt="Forms editor" src="docs/assets/screenshots/editor.png" width="100%" />
</p>

# Forms — a proposal for La Suite numérique

Create forms, share a link, collect answers — designed to fit in next to
[Drive](https://github.com/suitenumerique/drive) and [Docs](https://github.com/suitenumerique/docs).

> [!IMPORTANT]
> **This is an independent, third-party proposal — not an official La Suite project.**
> It is not affiliated with or endorsed by DINUM, ANCT or the La Suite numérique team.
> It reuses La Suite's open-source design system and conventions so that it *could* join the
> suite; whether it ever does is up to the La Suite maintainers.

> 🚧 **Status: working MVP, under active development.** You can build a form, publish it, share
> it with collaborators, send it (link, embed code, QR code, pre-filled links), collect responses
> and explore them (charts, table, one-by-one view, CSV/XLSX/ODS export), with email
> notifications and respondent receipts. Still to come: the Drive spreadsheet, conditions and
> pages, and the Kubernetes/Helm deployment. See the
> [roadmap](docs/plan/09-roadmap.md) for what is done and what is next.

## What it does

📝 **Build** — questions as blocks on a page, properties on the side, drag to reorder.<br>
📨 **Get notified** — an email for every new response, and a copy for the respondent.<br>
📊 **Understand** — live charts, totals and places left; a table and one-by-one view.<br>
🗂️ **Keep it in Drive** — responses flow into a spreadsheet in your Drive, updated automatically.<br>
🔒 **Respect people** — anonymous evaluations, no tracking on the respondent page, GDPR retention.

## A quick tour

| | |
|---|---|
| ![Forms list](docs/assets/screenshots/forms-list.png) | ![Responses summary](docs/assets/screenshots/responses-summary.png) |
| **Your forms**, like files in Drive | **Results** that answer real questions: *how many people to feed?* |
| ![Respondent page](docs/assets/screenshots/respond.png) | ![Spreadsheet in Drive](docs/assets/screenshots/drive-sheet.png) |
| **The respondent page**: just the form, accessible, works anywhere | **A spreadsheet in Drive**, kept up to date |
| ![Teacher view of anonymous course feedback](docs/assets/screenshots/teacher-view.png) | |
| **Anonymous course feedback**: teachers see results, never names | |

<p align="center">
  <img alt="Respondent page on a phone" src="docs/assets/screenshots/respond-phone.png" width="260" />
  &nbsp;&nbsp;
  <img alt="Editor on a phone" src="docs/assets/screenshots/editor-phone.png" width="260" />
</p>

## Try the prototype

Open [`docs/mockup/index.html`](docs/mockup/index.html) in a browser — everything is clickable:
create a form, publish it, answer it, and watch the email and the Drive spreadsheet update.

## Getting started (development)

Forms runs like the other La Suite apps: Docker Compose and a Makefile. You need
[Docker](https://docs.docker.com/get-docker/) with the Compose plugin and GNU Make.

```bash
make bootstrap   # build images, create env files, migrate, build mails, start everything
make demo        # optional: reset the database and create demo users, forms and responses
```

Then open http://localhost:8700 and log in with `forms` / `forms` (Keycloak realm `forms`).
The Django admin is at http://localhost:8701/admin (`admin@example.com` / `admin`, see
`make superuser`).

Everything uses the **87xx** port block so Forms can run next to Drive or Docs:

| Service | URL |
|---|---|
| Frontend | http://localhost:8700 |
| Backend API (Django) | http://localhost:8701/api/v1.0/ — Swagger at `/api/v1.0/swagger/` |
| Keycloak (via nginx) | http://localhost:8702 (admin console: `admin` / `admin`) |
| Mailcatcher | http://localhost:8703 |
| PostgreSQL / Redis | `localhost:8704` / `localhost:8705` |
| MinIO API / console | http://localhost:8706 / http://localhost:8707 |

Useful targets (run `make help` for the full list):

```bash
make run          # start the stack        make stop / make down
make migrate      # apply migrations       make makemigrations
make test         # backend tests         make test-back-parallel
make lint         # ruff + pylint          make frontend-lint
make mails-build  # build email templates from src/mail
make run-tests-e2e -- --project chromium   # Playwright end-to-end tests
```

Local settings go in the git-ignored `env.d/development/*.local` files.

## Read the plan

Everything about the product, architecture, data model, API, Drive integration, security,
Kubernetes and the roadmap is in **[docs/plan](docs/plan/README.md)**.

## License

[MIT](LICENSE), like the La Suite apps. See the notice in the license file about this project's
unofficial status.

## Built with

Django · Next.js · [La Suite UI kit](https://github.com/suitenumerique/ui-kit) · PostgreSQL ·
Celery · S3 · OIDC (ProConnect/Keycloak) · Helm — the same stack as the rest of La Suite.
