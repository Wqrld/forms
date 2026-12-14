# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- ✨(frontend) edit options faster: Enter inserts below, Backspace removes an
  empty option, a multi-line paste adds one option per line
- ✨(frontend) navigate questions with Escape and the arrow keys
- ✨(frontend) delete a question at once with an undo toast instead of a
  confirmation
- 🎨(frontend) select the whole title when a question is selected by clicking
  its title
- ✨(frontend) show a published modal with the respond link after publishing
- ✨(frontend) configure the gaufre through the theme customization file and
  hide it by default
- ✨(frontend) add an inline required switch and a "Required" label on
  question blocks
- ✨(frontend) clarify Share vs Send: rename Share to Collaborate, move the
  response audience and pre-filled link into Send, cross-link both modals
- 🎨(frontend) size the form title to its content so the status sits next to
  it
- 🐛(backend) generate question keys from the first real title instead of
  leaving question_N
- 🐛(frontend) make the gaps between questions drop targets when reordering
  by drag and drop
- 🎨(frontend) hide the "accepting responses" badge in the top bar and fade
  out "Saved"
- 🎨(frontend) remove the move up and down buttons from the question
  properties panel
- 🐛(frontend) stop select menus from being cut off in the question
  properties panel
- 🎨(frontend) move the question key into a collapsed "Advanced" section of
  the properties panel
- 🔥(frontend) remove the information panel from the my forms page
- 🎨(frontend) make the inline required toggle subtle and focus the title of
  an empty question when selected
- 🎨(frontend) fix the contrast of the plus icon on the new form button
- ⬆️(backend) upgrade Django to 6.1.4 (fixes CVE-2026-132092 and
  CVE-2026-124827) and all other python dependencies to their latest versions
- ⬆️(frontend) upgrade the frontend dependencies, move to the flat eslint
  config of Next 16 and keep jest 29, i18next 25 and eslint 9 for now

### Fixed

- ✅(frontend) pick the visible status badge in the closing date e2e test
- 🎨(backend) format the invitation throttle test

### Added

- 👷(helm) publish the forms chart to GitHub Pages on changes
- 🔧(git) add a pre-commit hook (`make install-hooks`) running ruff,
  eslint and the changelog line-length check on staged files
- 🐛(frontend) hide the hard-coded "space / document" link description of the
  share modal
- 💄(frontend) make the form top bar, explorer and respond page responsive on
  laptop and phone widths, and shorten the share modal hints
- 🔒️(backend) limit invitations to 250 per day and per sender, and show a
  cleaned form title (no links, 60 characters) in invitation emails
- ✨(frontend) add an Individual view to the responses tab to read one response
  at a time, with newer/older navigation (arrow keys) and delete; a table row
  opens it instead of the side panel
- 🔧(project) run the compose services as root in rootless docker, and make the
  keycloak postgresql healthcheck use the configured user
- ✨(frontend) insert a question between two blocks, from the outline or with
  alt+enter, with the cursor in its title
- ✅(e2e) wait for the editor to render after a reload before reading titles
- ⬆️(backend) upgrade django, djangorestframework and brotli, which had
  security fixes
- 🔒️(docker) remove pip from the production backend image
- 💚(backend) keep pylint out of the virtualenv and fix what it reports
- ✅(backend) stop the drive redirect test depending on the local environment
- 💚(ci) pin the trivy action to v0.36.0, as the 0.33.1 tag is gone
- ♻️(project) replace minio with garage in compose, ci and the dev cluster
- 💚(ci) run the e2e tests on ubuntu 24.04, which playwright supports
- ✨(backend) schedule the opening and closing of a form and limit its
  responses
- ✨(frontend) add the schedule and the response limit to the settings and
  the status badges
- ✨(backend) add the number, rating and time question types
- ✨(frontend) add the number, rating and time questions to the editor,
  respond page and results
- ✨(helm) add the forms helm chart, helmfile and local kind/tilt tooling
- 👷(ci) add the helm lint workflow
- 👷(ci) add lint, test, e2e and image build workflows
- 🐳(docker) default the production images to an un-privileged user and
  disable gunicorn's control socket
- ✨(backend) send a daily digest of new responses
- ✨(frontend) offer the daily digest in the notifications popover
- ✨(backend) export large response sets asynchronously with an export ready
  email
- ✨(frontend) tell the user when an export is prepared by email
- 🌐(backend) fill the dutch and french translations of the emails and api
  messages
- 🌐(frontend) complete the dutch translations
- ✨(frontend) add the outline to the editor
- ✨(frontend) add the grid view and the info panel to the explorer
- ✨(frontend) show drive connection errors and add the drive e2e spec
- ✨(backend) add the drive offline-access consent flow
- ✨(backend) add the direct drive client with token refresh
- ✨(frontend) add the drive spreadsheet card to the responses tab
- ✨(backend) sync the responses to a spreadsheet in drive, with a fake drive
  for development
- ✨(frontend) add pre-filled links and hidden fields
- 🔒️(backend) harden the respond api: proxies, size limits, response cap,
  form blocking
- ✨(backend) add question keys and hidden fields for pre-filled links
- ✨(frontend) add a preview of the draft to the editor
- ✨(frontend) add a qr code tab to the send modal
- ✨(backend) send respondents a copy of their answers, verified emails only
  by default
- ✨(frontend) add the notifications bell, the unsubscribe page and the copy
  checkbox
- ✨(backend) email collaborators about new responses, with burst summaries
  and one-click unsubscribe
- 🎉(project) bootstrap forms proposal: design, plan and prototype
- 🔧(project) add Makefile, compose stack, Keycloak realm and dev tooling
- ✨(backend) bootstrap django project with users, OIDC login and config API
- ✨(backend) add celery app, e2e user-auth endpoint and demo command
- ✨(mail) add mjml pipeline with a base layout template
- ✨(frontend) bootstrap next.js app with auth, config, i18n and app shell
- ✨(backend) add forms, questions, versions and responses models
- ✨(backend) add forms and questions authoring api
- ✨(backend) add public respond api and responses api
- 🎨(frontend) add design tokens mapping the prototype onto ui-kit tokens
- ✨(frontend) add forms api hooks, forms explorer and form layout
- ✨(frontend) add form editor with blocks, gutter and properties panel
- ✨(frontend) add public respond page
- ✨(frontend) add responses tab with summary, table and export
- ✨(frontend) add form settings tab
- ✅(e2e) add playwright specs for the authoring and respond flows
- ✨(backend) add form accesses, invitations and users search api
- ✨(frontend) add share modal for form accesses and invitations
- ✨(frontend) add send modal with respond link and embed code
- ✨(backend) add realistic forms and responses to the demo command
- ✨(frontend) add charts to the responses summary
- ✨(backend) add regenerate-slug endpoint
- ✨(frontend) add reset link and respond page embed mode
- 🔒️(nginx) allow framing of the respond page only
- ✨(backend) add form link configuration endpoint
- ✨(backend) add delete-all responses and question texts endpoints
- 🔒️(backend) throttle the regenerate-slug endpoint
- ✨(frontend) add link settings to the share modal
- ✨(frontend) add delete all responses and see all text answers
- 🎨(frontend) center the responses column and stick the form top bar
- ✨(frontend) add search and period filter to the responses table
- ✨(frontend) add trash view and title search to the forms explorer

### Fixed

- 🐛(backend) stop HTML-escaping the plain text part of the invitation and
  Drive sync failure emails
- 🐛(frontend) fix api contract and draft-saving issues found in review
- 🐛(backend) rename the respond honeypot field so browsers do not autofill
  it
- 🐛(backend) allow the If-Match header in CORS preflights
- 💚(e2e) fix the forms e2e specs on their first run
- 💄(frontend) align editor, explorer, settings and share modal with the
  prototype
