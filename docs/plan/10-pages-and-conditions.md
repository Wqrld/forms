# 10 — Pages & conditional questions

Milestone: **v0.2a** (see 09-roadmap). Two separate concepts that combine:

| Concept | Solves | Example |
|---|---|---|
| **Pages** (sections) | Long forms feel like a wall of questions | Course feedback: *About you* → *The course* → *Open comments* |
| **Conditions** ("show if") | Irrelevant questions | BBQ: don't ask *What will you bring?* if *Are you coming?* = No |

We deliberately do **not** copy Google Forms' model, where logic only exists as "after this
section, go to section X based on the answer". That forces authors to create sections just to hide
one question, and the resulting jump graph is hard to read and easy to break. Instead, every
question **and** every page can have a visibility condition; page order is always linear.
(Google-style "go to section" jumps can be expressed as conditions on the pages in between, and
the Google Forms importer converts them that way.)

## 1. Behaviour

### Pages
- A **page break** block splits the form. Each page has an optional title and description.
  The first page is implicit (the form header).
- Respondents see one page at a time with **Back** / **Next**, the last page has **Submit**.
  A progress indicator shows "Page 2 of 3" plus a bar (setting *Show progress*). The count
  only includes pages that are currently visible.
- **Validation per page**: *Next* validates the current page only (error summary + focus, same as
  on submit). *Back* never validates.
- Answers are kept when going back and forth; the URL carries `#page-2` so browser Back works and
  a reload returns to the same page (answers restored from the draft).
- Forms without page breaks behave exactly as today (one page, no progress bar).

### Conditions ("Show this question only if…")
- Any question, text block or page can have a condition referring to **an earlier question**
  (never a later one, so conditions can't form cycles and can always be evaluated top-down).
- Supported in v0.2a:
  - choice questions (single, multiple, dropdown): *is* / *is not* / *includes* / *doesn't
    include* one or more options; *is answered* / *is not answered*;
  - number & linear scale & rating: `=`, `≠`, `<`, `≤`, `>`, `≥`;
  - text & email & date: *is answered* / *is not answered*.
- Several rules on one target are combined with **all** (AND) or **any** (OR), chosen per target.
  No nested groups in v0.2a (covers the BBQ, course-feedback and registration cases; nesting can
  come later without a data migration).
- A condition on a **page** hides the whole page (and skips it in Next/Back and the progress count).
- Hidden questions are **not required**, are **not validated**, and their answers are **dropped on
  submit** (if a respondent answered *I'll bring: salad*, then switches to *Not coming*, the salad
  is not stored and doesn't consume a place).
- The condition is evaluated live on the respond page: questions appear/disappear in place on the
  same page (with a short, reduced-motion-safe transition and an `aria-live` notice
  "1 new question below"), pages are re-evaluated when pressing Next.

## 2. Editor UX (Docs-style page, see 07)

```
│  Summer BBQ 2026                                                     │ Question 4               ✕ │
│  ──────────────────────────────────────────────────────────────      │ Type   [◉ Multiple choice ▾]│
│     1. Your name *                                                   │ Required               [●] │
│     2. Are you coming? *                                             │ ────────────────────────── │
│        ○ Yes   ○ No, maybe next time                                 │ Show this question         │
│                                                                      │ (•) Always                 │
│  ╌╌╌╌╌╌╌╌╌╌╌ Page 2 · Practical details ╌╌╌╌╌╌╌╌╌╌╌ ⋮                 │ ( ) Only if…               │
│  ⑂ Shown if “Are you coming?” is Yes                                 │   [2. Are you coming? ▾]   │
│                                                                      │   [is ▾]  [Yes ▾]          │
│     3. How many guests are you bringing?                             │   + Add rule   (all ▾)     │
│        ┆ Number ┆                                                    │ ────────────────────────── │
│ + ⠿ ┌───────────────────────────────────────────────────────┐        │ Used by: none              │
│     │ 4. I'll bring…                    ⑂ if 3. Guests > 0   │        │                            │
│     │ ○ A salad                                 4 / [6]  ✕   │        │                            │
│     └───────────────────────────────────────────────────────┘        │                            │
```
- **Page break** is an item in the *Add* menu (and gutter **+**); it renders as a full-width
  dashed divider with the page number and an editable title. Drag it like any block to move the
  boundary. The outline groups questions under page headings and can collapse pages.
- **Conditions are edited in the right properties panel** ("Show this question: Always / Only
  if…") with plain-language rule rows: `[question ▾] [operator ▾] [value ▾]`. Only earlier
  questions are listed; values for choice questions are picked from their options (never typed).
- Blocks with a condition show a small **⑂ chip** ("Shown if *Are you coming?* is Yes") so the
  logic is visible while scanning the page, without opening anything. Clicking the chip selects
  the block and focuses its condition.
- The properties panel of a question lists **"Used by"**: which later questions/pages depend on it.
- **Safety rails**:
  - deleting or changing the type of a question that others depend on shows a confirmation
    listing the dependents; removing an option that is referenced flags those rules as broken;
  - moving a question **below** one that it controls, or moving a dependent **above** its source,
    is allowed but flags the rule as broken (red chip) and blocks *Publish* with a clear message
    ("Question 4 depends on question 6, which now comes after it");
  - the pre-publish checklist lists all broken rules with "Go to question" links.
- **Preview** lets authors test paths; a *Logic overview* (⋮ → "View logic") lists all rules as
  sentences in form order — useful for review and accessibility of the editor itself.

## 3. Results, exports & the Drive sheet
- **Summary** counts are per question over respondents who **saw** it: "I'll bring… · 31 answered ·
  shown to 33 of 41". Percentages use *answered* as denominator (as today).
- **Table / exports / Drive sheet**: hidden questions are empty cells (not "N/A"), so formulas and
  pivot tables keep working; no extra columns.
- **Option quotas** only count stored answers, so answers dropped because a question became hidden
  never take a place.
- **Completion analytics** (P3) report drop-off **per page**, which is one of the main benefits of
  splitting a form.

## 4. Data model (changes to 03)
- New question type `page_break` (title, description; no answer). Pages are derived from the
  ordered question list, so reordering stays a single operation.
- Replace the previous `logic` field (`{"option_id": "go_to_section_id"}`) with **`condition`**:
```jsonc
{
  "match": "all",                       // "all" | "any"
  "rules": [
    {"question": "q_coming", "op": "is", "value": ["o_yes"]},
    {"question": "q_guests", "op": "gt", "value": 0}
  ]
}
```
  `op` ∈ `is`, `is_not`, `includes`, `excludes`, `answered`, `not_answered`, `eq`, `ne`, `lt`,
  `le`, `gt`, `ge`. Validated with pydantic per source question type; references must point to an
  earlier question in the **same version**.
- One shared evaluator implemented twice from the same spec and test vectors: Python (server
  validation on submit) and TypeScript (respond page). A JSON file of test cases in the repo is run
  by both test suites, so they can't drift.

## 5. API & validation (changes to 04)
- Submit pipeline step 3 becomes: evaluate visibility top-down over the version schema → drop
  answers of hidden questions → validate only visible questions (required, types, rules) → store.
- `GET /public/forms/{slug}/` includes `condition` and `page_break` blocks in the schema; no extra
  endpoint is needed (evaluation is client-side for UX, server-side for truth).
- Server-side drafts (`ResponseDraft`) store `current_page`.

## 6. Accessibility
- Each page is a `<form>` step with its page title as heading and focus moved to it on Next/Back.
- Progress is text ("Page 2 of 3") plus a `<progress>` element, never colour only.
- Questions appearing/disappearing announce politely; focus is never moved by a condition change.
- Back/Next are real buttons, in a consistent position, reachable before the footer.

## 7. Tests
- Evaluator: shared JSON test vectors (all operators × types, all/any, hidden page containing a
  source question → dependents hidden too).
- Submit: hidden-required question not enforced; answers of hidden questions dropped; quota not
  consumed by dropped answers; stale version with broken rule rejected cleanly.
- Editor: broken-rule detection on move/delete/type change; publish blocked; "Used by" correct.
- E2E (Playwright): BBQ path *No* skips page 2 and submits; *Yes* shows page 2 and requires it;
  Back keeps answers; keyboard-only run; axe on each page.
