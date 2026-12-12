# 07 — UI / UX design

Principle: **an author who knows Drive should feel at home instantly; a respondent should see
nothing but the form.** Every authoring screen uses the same shell as Drive (ui-kit `MainLayout`,
header with logo + Feedback, `LaGaufreV2`, `UserMenu` + `LanguagePicker`, left panel, optional
resizable right panel). The respondent page uses a deliberately minimal layout.

## 0. Identity
- Name: **Forms** (FR: *Formulaires*; NL: *Formulieren*; DE: *Formulare*).
- Logo: same construction as Drive's (icon + wordmark + `α` badge while alpha), icon = a
  form/checklist glyph in the theme's logo colors (`logo-1/2-light`), provided as theme tokens
  `logo.src`, `logo-icon.src`, `favicon.src` in `apps/forms/cunningham.ts`.
- Themes: **`default` / `dark`** (La Suite's own theme — the shipped default, usable by any operator,
  including commercial SaaS), plus `dsfr-light`/`dsfr-dark`/`anct-light` selectable at runtime with
  `FRONTEND_THEME` for French State deployments only (DSFR terms) — inherited from ui-components, no new
  global tokens. All colors via `var(--c--contextuals--…)`; no hard-coded hex.
- **No per-form accent colours or Google-style card stripes.** Forms look like every other La Suite
  page: flat white surfaces (`background.surface.secondary`), thin `border.surface.primary` borders,
  4px radius, the theme's font (Marianne in DSFR/ANCT State deployments — reserved for State services, so not
  embedded in this third-party repo or its demos), neutral selection (`background.semantic.contextual.primary`), brand blue only
  for primary actions and links. Branding of a form is limited to an organisation logo/header image
  (P2, via organisation defaults).

## 1. Forms explorer (`/forms`)

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ [▤] Forms α   (feedback)                                       My account ▾   文A EN ▾   ⣿⣿⣿ │
├────────────────────────┬─────────────────────────────────────────────────────────┬───────────┤
│ ┌──────────────┐ ˅ 🔍  │  My forms   4 forms                                     │ Team lunch  ✕ │
│ │ + New form   │       │ ┌─────────────────────────────────────────────────────┐ │ ┌───────────┐ │
│ └──────────────┘       │ │ Name                Status       Responses  Modified │ │ │    ▤      │ │
│ ░ ▤ My forms        3 ░│ ├─────────────────────────────────────────────────────┤ │ │ 2 questions│ │
│   👥 Shared with me  2 │ │ ▤ Team lunch 👥3    [Accepting]     132  3 min · You ⋯│ │ └───────────┘ │
│   🕘 Recent          5 │ │░▤ Sat. survey 2026  [Closed]      1 204  2 d · Marie ⋯░│ │ [Open][Share] │
│   ☆ Favorites        1 │ │ ▤ Onboarding quiz   [Draft]           —  1 w · You   ⋯│ │ Status        │
│ ─────────────────────  │ │ ▤ Event sign-up 👥3 [Accepting]      48  1 mo · You  ⋯│ │ [Accepting]   │
│   🗑 Trash           0 │ └─────────────────────────────────────────────────────┘ │ Responses 132 │
│                        │                                                         │ Sheet  Drive ↗│
│ Footer: short          │        (light grey page, white bordered list)           │ Owner  You    │
│ (product footer text)  │                                                         │               │
└────────────────────────┴─────────────────────────────────────────────────────────┴───────────────┘
 ░ = neutral grey selection (contextual.primary), as in Drive — not a blue tint
 [ ] = ui-kit Badge (4px radius, semantic colour, no dot) · ▤ = neutral form icon (no per-form colour)
```
- Left panel = Drive's `ExplorerTreeActions` pattern (primary **+ New form** button + search icon)
  and a nav list built like Drive's `ORDERED_DEFAULT_ROUTES` (no tree — forms are flat).
- **+ New form** = instant create (no modal) → navigates to the editor with title focused. Its
  dropdown chevron (P2) offers "From template…".
- Grid: `DataGrid`-style table copied from Drive's `EmbeddedExplorerGrid` (react-table, infinite
  scroll, keyboard nav, multi-select + selection bar with *Move to trash*). Status uses `Badge`
  (`success` Accepting, `neutral` Closed, `info` Draft). Shared icon + count like Drive.
- Row ⋯ / right-click (`ContextMenu`): Open, Copy respond link, Share, Duplicate, Favorite, Info,
  Move to trash. Double-click opens the editor.
- Right panel (info) = `ExplorerRightPanelContent` pattern with `InfoRow`s.
- Empty state: illustration + "Create your first form" CTA.
- Trash view identical to Drive (restore / delete forever, 30-day notice).
- Mobile (< 1024 px): left panel becomes the burger overlay with Gaufre & UserMenu inside
  (`LeftPanelMobile`), grid becomes the mobile cell list (title + "132 responses · 3 min ago").

## 2. Editor (`/forms/[id]/edit`)

```
┌──────────────────────────────────────────────────────────────────────────────────────────────┐
│ [▤] Forms α                                                    My account ▾   文A EN ▾   ⣿⣿⣿ │
├──────────────────────────────────────────────────────────────────────────────────────────────┤
│ ← My forms  Team lunch  [Published] Saved ✓   ↶ ↷  👁  Share  [Send]  [Publish changes]  ⋮   │
│                         Questions │ Responses 132 │ Settings                                     │
│                        ━━━━━━━━━━━                                                             │
├───────────────────┬──────────────────────────────────────────────────────┬───────────────────┤
│ OUTLINE           │                                                      │ Question 2      ✕ │
│ ⠿ 1 Your name     │  Team lunch                         (H1, 32px)       │                   │
│░⠿ 2 Which day?   ░│  Tell us when you're available.     (15px, grey)     │ Type              │
│ ⠿ 3 Diet          │  ──────────────────────────────────────────────────  │ [◉ Multiple ch. ▾]│
│ ⠿ 4 Comments      │                                                      │ Required      [●] │
│                   │     1. Your name *                    (16px)         │ "Other" option[ ] │
│ + Add question    │        ┆ Short answer text          ┆ (dashed box)   │ Limit places  [●] │
│                   │                                                      │ When full         │
│                   │ + ⠿ ┌────────────────────────────────────────────┐   │ [Show as full  ▾] │
│                   │     │ 2. Which day suits you?____________________│   │ ───────────────── │
│                   │     │    Help text (optional)                    │   │ Show only if…  v0.2│
│                   │     │ ○  Tuesday 16              18 / [20]   ✕   │   │ Shuffle order  v0.2│
│                   │     │ ○  Thursday 18             20 / [20]   ✕   │   │ ───────────────── │
│                   │     │ ○  Add option  or add “Other”              │   │ ↑ Move up         │
│                   │     └────────────────────────────────────────────┘   │ ↓ Move down       │
│                   │       (active block: 1px border, no shadow/bar)      │ ⧉ Duplicate       │
│                   │                                                      │ 🗑 Delete          │
│                   │     3. Diet                                          │                   │
│                   │     ○ None   ☐ Vegetarian   ☐ Vegan    (14px, dark)  │ (no question      │
│                   │                                                      │  selected → form  │
│                   │     4. How familiar are you?                         │  properties:      │
│                   │     Not at all  1  2  3  4  5  Expert                │  status, reach,   │
│                   │                 ○  ○  ○  ○  ○                        │  versions)        │
│                   │                                                      │                   │
│                   │  [ + Add question ]   7 questions · ? shortcuts      │                   │
└───────────────────┴──────────────────────────────────────────────────────┴───────────────────┘
 + ⠿ = hover gutter (add below / drag handle), shown on hover, focus and the active block (Docs pattern)
 White document page; left/right panels are MainLayout panels with thin borders, as in Drive.
```

> **Style decision (after prototype review):** the editor follows **Docs** (a white document page
> with blocks and a hover gutter for "+" and drag handle) plus Drive's **right panel** for
> properties, instead of Google Forms' floating cards on a grey canvas. The clickable prototype in
> `docs/mockup/index.html` is the visual reference.
>
> **Editor vs respondent page:** question previews in the editor use the **respondent type scale**
> (16px question titles, 14px answers in body colour, 18px controls) so nothing changes size when a
> block becomes active and the preview tab holds no surprises. The editor is only **denser**
> (tighter vertical spacing) and adds authoring aids (question numbers, gutter). Text answers are
> previewed as dashed placeholder boxes (one line for short answers, taller for paragraphs, narrow for
> dates) so they read as "preview", not as fields to fill in.

Layout
- `MainLayout` with **right panel = Question properties** (type, required, "Other" option, place
  limits, v0.2 rules, move/duplicate/delete); shows form properties when no question is selected.
  On tablet/mobile the right panel is hidden and a compact footer appears inside the active block.
- `MainLayout` with **left panel = Outline** (ordered list of questions; click scrolls & activates;
  drag to reorder; collapsible on desktop, hidden on mobile). This mirrors Docs' table of contents
  and gives Forms a Drive-like left panel without inventing a new layout.
- **Form toolbar** below the app header: breadcrumb `← My forms / <title>` (title as text,
  truncated with an ellipsis; it is edited in the page's H1, like Docs), status badge, save
  indicator (`Saving…` / `Saved ✓` / `Offline – retrying`), undo/redo, **Preview**, **Share**, and
  **one primary action that follows the state**: *Publish* (draft) → *Publish changes* (published
  with unpublished edits, with *Send* as secondary) → *Send* (published, no changes). No disabled
  "Published" button: the badge already says so. ⋮ menu: Version history, Duplicate, pre-filled
  link (P2), blank PDF (P2), shortcuts, Move to trash. On phones only back, title, Preview, the
  primary action (icon) and ⋮ remain.
- **Shift-click multi-select** in the outline: click a question, shift-click another to select the
  range. Bulk actions (duplicate, move, delete, change type) apply to all selected. This mirrors
  Google Forms and is essential when authors need to copy a block of related questions.
- `Tabs` (ui-kit) for **Questions | Responses (n) | Settings**, left-aligned under the breadcrumb;
  each tab is a route so it's linkable.
- **Responses summary** leaves identity questions (autofilled name, email) out of the charts and
  points to the Table; free-text answers show 3 at a time in a plain divided list. The Table hides
  the separate "Email" column when the form already has an email question.
- Centered document column (max-width ≈ 820 px) on a white page, questions as blocks separated by
  spacing; hover shows the gutter (`+` add below, drag handle); the active block gets a 1px
  `border.surface` outline — no shadow, no coloured bar.

Question blocks
- One **active** block (editable) at a time; others render as a read-only preview built from the
  respondent components (same type scale). Click or `Enter` activates.
- Active block, inline: title (borderless input with underline, auto-grow), help text, and the
  type-specific body (registry component): option labels, place limits, scale labels.
- Right panel (properties): type selector (`Select` with `OptionWithRender` icon + label),
  **Required** `Switch`, "Other" option, place limits + "when full" behaviour, v0.2 rules
  (validation, unique answers, autofill, branching, shuffle) and actions (move, duplicate, delete
  with an undo toast instead of a confirm).
- Choice options: inline inputs; `Enter` adds next option; paste multi-line text → one option per
  line; drag handle per option; "Add 'Other'".
- Adding: hovering (or focusing) the gap above a block shows a line with a **+** that inserts
  there; the gutter **+** inserts below its block; an **Add question** button sits under the last
  block and in the outline. All open the same compact type `DropdownMenu`, and the cursor lands in
  the new question's title. `Alt+Enter` adds a question of the same type below the selected one.
  Image and section (P2) are in the same menu.
- Reorder: `@dnd-kit/sortable` for both blocks and options; keyboard: focus the handle, `Space` to
  lift, arrows to move, `Space` to drop (dnd-kit's accessible announcements, translated).
- Validation hints inline (e.g. "Add at least one option") and a pre-publish checklist modal if
  there are blocking issues.
- After the first response exists, editing a published question shows an `Alert` (info):
  "Changes will apply to new responses. Existing answers are kept." Deleting a question with answers:
  `ConfirmationModal`.

Viewer experience (e.g. a teacher receiving a course-feedback copy)
- Opening a form where you are **Viewer** lands on **Responses** (list action "View results",
  double-click). The toolbar shows a *Viewer* badge instead of Share / Send / Publish; the
  Questions tab is a read-only document (no gutter, no outline handles, no properties); Settings
  are shown disabled with "View only — <owner> manages these settings".
- Anonymous forms show an info `Alert` on Responses ("identity isn't stored; text answers appear
  from N responses") and dates in Individual view are shown per day only.

## 3. Responses tab (`/forms/[id]/responses`)

```
 (same app header + form toolbar + tabs as the editor; light grey page, white bordered panels)

 132 responses                     Accepting responses [●]   [⬇ Download ▾]   🔔   ⋮
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │ ▦  Team lunch (responses).xlsx                         [↗ Open in Drive]   ⋮           │
 │    My files › Forms · ● Synced 1 min ago                                               │
 └────────────────────────────────────────────────────────────────────────────────────────┘
  Summary │ Table │ Individual
 ━━━━━━━━━
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │ Which workshop would you like to attend?                                               │
 │ 56 responses                                                                           │
 │ A · Open data        ██████████████████          18 (32%)  [2 left]                    │
 │ B · Accessibility    ████████████████████        20 (36%)  [Full]                      │
 │ C · Contributing     ████████████████            18 (32%)                              │
 └────────────────────────────────────────────────────────────────────────────────────────┘
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │ How familiar are you with the topic?       56 responses                                │
 │        ▆       █                                                                       │
 │   ▂    █   ▆   █   ▃                                                                   │
 │   1    2   3   4   5          Mean 3.4 / 5 · Not at all → Expert                       │
 └────────────────────────────────────────────────────────────────────────────────────────┘
 ┌────────────────────────────────────────────────────────────────────────────────────────┐
 │ Anything we should know?                   31 responses                                │
 │ ┌ Looking forward to it! ─────────────────────────────────────────────────────────────┐│
 │ ┌ Is there parking near the venue? ───────────────────────────────────────────────────┐│
 │ [Load more (26)]                                                                       │
 └────────────────────────────────────────────────────────────────────────────────────────┘
 Bars and histogram use the brand colour on a neutral track; chips use Badge/chip styles.
```
- Drive card states: *Not connected* (button "Connect Drive"), *Not linked* ("Create spreadsheet"
  → small `Modal` with destination [My files › Forms ▾ / Choose folder…] + format radio),
  *Syncing* (spinner), *Synced*, *Waiting (file open in editor)*, *Error/Paused* (`Alert` warning +
  "Reconnect" / "Recreate" / "Sync now"). Hidden entirely when `DRIVE_INTEGRATION_ENABLED=false`.
- 🔔 opens a popover: "Email me for every new response / Daily digest (P2) / Off" + "Include
  answers in emails" — writes `NotificationSubscription`.
- **Summary**: per-question cards. Charts are in-house, token-themed SVG components:
  `HorizontalBarChart` (choices, checkboxes, dropdown), `Histogram` (scale, rating),
  `GridChart` (grids: grouped bars), `TextAnswerList` (paginated, searchable), `DateList`.
  Every chart has a visually-hidden data table for screen readers and a "Copy as table" action.
- **Table**: `DataGrid` with frozen first columns (#, date, email), one column per question,
  horizontal scroll, sorting by date, pagination; row click → Individual view of that response.
- **Individual**: `Pagination`-style "‹ 12 of 132 ›", the response rendered with the respondent
  components in read-only mode, delete (`DeleteConfirmationModal`), print.
- ⋯: Delete all responses, Download uploaded files (P2), Print summary.

## 4. Settings tab
Grouped cards with `Switch`/`RadioGroup`/`Select` rows, mirroring the order of 03 `FormSettings`:
1. **Responses** — Who can respond (Anyone with the link / Signed-in users / Only invited people),
   Collect emails (No / Verified / Respondent input), Send respondents a copy (Off / When requested /
   Always), Limit to one response, Allow editing after submit (P2).
2. **Availability** — Accepting responses, "Accept responses from / until" (native
   `datetime-local` inputs in the browser's time zone, which is named under them; saved when the
   field is left; Clear link), "Limit the number of responses" switch + number field (default 100),
   Closed message. These are live settings (applied at once, not draft). Status badges show the
   effective state everywhere: "Accepting responses", "Opens Mon 12 Jan, 09:00", "Closed on 12 Jan",
   "Closed · limit reached", "Closed"; the Responses toolbar and Settings explain a closure that
   comes from the schedule or limit. Respond page: "This form opens on …" (no questions), or the
   closed message (else a message naming the deadline / limit).
3. **Presentation** — Confirmation message, Show progress bar (P2), Shuffle question order (P2),
   "Submit another response" link, organisation logo / header image (P2).
4. **Privacy** — Privacy notice text, **Delete responses**: Never / N days after submission /
   On a date (`DatePicker`) (P2, see 08 §Retention).
5. **Notifications** — same controls as the 🔔 popover.

## 5. Share & Send
- **Share** = ui-kit `ShareModal` wired exactly like Drive's `ItemShareModal` (accesses,
  invitations, user search, link reach for *edit* access, `ShareModalCopyLinkFooter`). Role labels
  adapted: Viewer ("Can see the form and responses"), Editor, Administrator, Owner.
- **Send** (new `Modal`, `ModalSize.MEDIUM`, `Tabs`): **Link** (respond URL, copy, "Shorten" not
  needed — slug is short; respond reach summary + "Change" shortcut), **Embed** (iframe snippet with
  width/height inputs), **QR code** (P2, PNG/SVG download), **Email** (P2, restricted forms: send
  invitations to the allow-list).
- Ensure the two links can't be confused: the Share modal footer copies the *editor* link and says
  "Collaborators link"; the Send modal says "Respondents link".

## 6. Respond page (`/f/[slug]`)

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ [▤] Forms                                                            文A EN ▾   ☾        │  56px top bar
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                  white page, centred column max-width 720 px                             │
│                                                                                          │
│     Team lunch                                              (H1, 32px, theme font, bold)    │
│     Tell us when you're available.                          (15px, grey)                 │
│     👤 Signed in as marie@… · Switch account                       * Required            │
│     ────────────────────────────────────────────────────────────────────────             │
│     ┌ 1 question needs your attention ─────────────────────┐  (error summary, role=alert)│
│     │ • Which day suits you?: This question is required     │                            │
│     └───────────────────────────────────────────────────────┘                            │
│                                                                                          │
│     Your name *                                                         (16px legend)    │
│     ┌──────────────────────────────────────────────────────────┐                         │
│     │ Marie Dupont                                         🔒   │  (filled from profile)  │
│     └──────────────────────────────────────────────────────────┘                         │
│                                                                                          │
│   ┃ Which day suits you? *                                                               │
│   ┃ ○ Tuesday 16      ○ Thursday 18 [Full]      ○ Other: [__________]                    │
│   ┃ ⓘ This question is required                (red left border on error, no card)      │
│                                                                                          │
│     ────────────────────────────────────────────────────────────────────────             │
│     ☐ Send me a copy of my responses (we'll verify your address first)                   │
│     🔒 Your answers are processed by … (author's privacy notice)                          │
│     [ Submit ]                                                       Clear form          │
│     ────────────────────────────────────────────────────────────────────────             │
│     Made with Forms          · Never submit passwords · Report abuse · Accessibility     │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```
- La Suite page style: thin top bar with the Forms logo, language picker and theme switch; white
  page; title as H1; questions as plain fieldsets separated by spacing (no cards); errors marked
  with a red left border plus the error summary at the top.
- No `MainLayout` left panel, no Gaufre/UserMenu for anonymous respondents (a compact "Sign in"
  link appears only when `response_reach=authenticated`). In embed mode (`?embed=1`) the top bar
  and footer are hidden so embedded forms look native to the host page.
- Built with ui-components inputs through the shared **question registry** (same components as
  editor preview & Individual view → one rendering code path).
- react-hook-form + schema built from the version JSON; client validation mirrors server
  registry; server errors mapped back per question; focus moves to the first error and an
  error summary is announced (`aria-live`) — RGAA requirement.
- Draft persistence: answers saved to `localStorage` per slug (wrapped in try/catch) so a reload
  doesn't lose work; cleared on submit.
- States: Closed (`closed_message`), Login required (button → OIDC login with `returnTo`),
  Not invited, Already responded (+ edit link if allowed), Not found.
- **Confirmation** (`/f/[slug]/done`): confirmation message, "Submit another response" (if allowed),
  "Edit your response" (P2), and for signed-in users a discreet "Create your own form" link.
- Performance budget: respond page JS < 150 KB gz; no PostHog; fonts from ui-components (theme font: Hanken Grotesk in `default`, Marianne only in State themes).

## 7. Component mapping (ui-components 1.x)

| Need | Use |
|---|---|
| Shell, header, panels | `MainLayout`, `Header`, `LeftPanel`, `LaGaufreV2`, `UserMenu`, `LanguagePicker`, `HelpMenu`, `Footer`, `Hero`, `HomeGutter`, `ReleaseNoteModal`, `OnboardingModal` |
| Lists | Drive's react-table grid pattern, `DataGrid` (responses table), `Pagination`, `QuickSearch` (search modal), `Badge` |
| Menus | `DropdownMenu`, `ContextMenu`, `Tabs` |
| Dialogs & feedback | `Modal`, `ConfirmationModal`, `DeleteConfirmationModal`, `Toast`/`useToastProvider`, `Alert`, `Tooltip`, `Popover`, `Spinner`, `ProgressBar` |
| Inputs | `Input`, `TextArea`, `Select`, `Checkbox(Group)`, `Radio(Group)`, `Switch`, `DatePicker`, `FileUploader`, `Field` |
| Sharing | `ShareModal`, `ShareModalCopyLinkFooter` |
| Icons | `@gouvfr-lasuite/ui-components/icons` (Grip, Plus, Copy, Trash, MoreVertical, Calendar, Clock, Upload, ImageAdd, Link, Share, Eye, Settings, Star, BulletedList, Table, FormatText, ChartFilled, Mail…) + Material Icons |

## 8. Components to build (in-app first, upstream to ui-kit later)

| Component | Notes | Upstream candidate |
|---|---|---|
| `SortableList` | dnd-kit sortable wrapper with keyboard + translated announcements | ✓ (ui-kit lacks one) |
| `QuestionCard` | active/inactive states, drag handle, footer actions | — (Forms specific) |
| `InlineEditableText` | auto-growing title/description editing | ✓ |
| `LinearScale` | radio row `min..max` with end labels; stacks on mobile; arrow-key roving | ✓ |
| `Rating` | stars/hearts radios | ✓ |
| `TimeField` | hh:mm segmented field (react-aria `TimeField`, already a transitive dep) | ✓ |
| `ChoiceGrid` | table of radios/checkboxes; mobile: one fieldset per row | ✓ |
| `HorizontalBarChart`, `Histogram`, `GridChart` | SVG, token colors, a11y tables | ✓ (no charts in kit) |
| `DriveSheetCard` | status card for the sync | — |
| `EmptyState` | illustration + text + CTA | ✓ |

## 9. UI for the additional features (P2/P3)

| Feature | Where | UI |
|---|---|---|
| Pre-filled link | Editor ⋯ → "Get pre-filled link" | Opens the respond page in *prefill mode* (banner "Fill in the answers to pre-fill, then Get link"); result shown in a `Modal` with copy button |
| Hidden fields | Settings → Responses | Tag-style list of keys + example URL; columns appear in Table |
| Option quotas & waitlist | Choice question card ⋯ → "Limit responses per option" | Number input next to each option, "When full: Hide choice / Waitlist" `RadioGroup`; Responses header shows "Workshop A 18/20" chips; respondent sees "Full" (disabled) or "Waitlist" `Badge` |
| Save & resume | Respond page | Discreet "Saved · Continue later" status under the submit button; on return an `Alert` "You have a saved draft — Resume / Start over" |
| Identity autofill | Short text/email card ⋯ → "Fill from user profile" | `Select` of claims + "Respondent can't change it" `Switch`; on respond page shown as a read-only field with a lock icon |
| Unique answer | Question card ⋯ → "Each answer must be unique" | Respondent error: "This value has already been submitted" |
| Consent | Question type selector | Checkbox with the consent text and an optional privacy link |
| Email verification | Respond page after submit | Step "Check your inbox" with code input (`Input`, `inputMode="numeric"`, autocomplete `one-time-code`) + resend |
| Version history | Editor ⋯ → "Version history" | Right panel listing versions (number, date, author), click → read-only preview in the center, "Restore as draft" button |
| PDF | Responses ⋯ (summary), Individual view (one response), Editor ⋯ (blank form) | Downloads |
| Undo / redo | Form toolbar | ↶ ↷ buttons + `Ctrl/Cmd+Z`, `Ctrl/Cmd+Shift+Z`; delete actions also offer "Undo" in the toast |
| Shortcuts | Everywhere in the editor | `?` opens a `Modal` listing shortcuts (add question `Alt+Enter`, duplicate `Ctrl+D`, move `Alt+↑/↓`, required `Ctrl+Shift+R`) |
| Teams as respondents | Settings → Who can respond → Only invited people | Combined picker: emails + People teams (team icon) |
| Response triage (P3) | Table & Individual | Status `Badge` column + `Select` in Individual view, assignee avatar (`UserAvatar`), notes thread under the response, filters "Assigned to me / Status" |
| Completion analytics (P3) | Responses → new sub-tab "Insights" | Funnel (views → starts → submits), drop-off per section bar chart, median time |
| Import (JSON P2, Google/Framaforms P3) | Explorer "+ New form" chevron → "Import…" | `Modal` with `FileUploader`, then an import report (`Alert` list of unsupported features) |
| Templates | "+ New form" chevron → "From template…" | Gallery `Modal` with categories `Tabs`, preview, "Use template" |

## 10. Accessibility & i18n
- WCAG 2.1 AA / RGAA 4.1 on the respond page is non-negotiable: fieldset/legend per question,
  `aria-required`, `aria-describedby` for help & errors, visible focus, 200% zoom, no color-only
  status, 44 px touch targets; axe checks in Playwright.
- Translations in `src/features/i18n/translations.json` (en, fr, nl, de from day one — Drive's
  header lists de but lacks it), cookie `forms_language`, user language synced to backend.
  Author-entered content is not translated (P3: multilingual forms).
- Dates/numbers formatted with `Intl` in the respondent's locale; stored ISO.
