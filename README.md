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

> 🚧 **Status: design phase.** This repository holds the product design, the implementation plan
> and a clickable prototype. Implementation starts with [Milestone 0](docs/plan/09-roadmap.md).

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

## Read the plan

Everything about the product, architecture, data model, API, Drive integration, security,
Kubernetes and the roadmap is in **[docs/plan](docs/plan/README.md)**.

## License

[MIT](LICENSE), like the La Suite apps. See the notice in the license file about this project's
unofficial status.

## Built with

Django · Next.js · [La Suite UI kit](https://github.com/suitenumerique/ui-kit) · PostgreSQL ·
Celery · S3 · OIDC (ProConnect/Keycloak) · Helm — the same stack as the rest of La Suite.
