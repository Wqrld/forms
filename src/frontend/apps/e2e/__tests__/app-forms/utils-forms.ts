import {
  APIResponse,
  Browser,
  BrowserContext,
  expect,
  Page,
} from "@playwright/test";
import { exec } from "child_process";
import path from "path";

/**
 * Helpers shared by the Forms e2e specs.
 *
 * Authentication goes through the backend e2e endpoint (`POST /api/v1.0/e2e/user-auth/`, only
 * loaded when the backend runs with the e2e settings, i.e. `make run-backend-e2e`), which
 * creates the user if needed and opens a Django session: no Keycloak round trip.
 * Every test uses its own random user, so tests never see each other's forms and the database
 * does not have to be cleared (set E2E_CLEAR_DB=1 to also run `make clear-db-e2e` per test).
 */

export const API_ORIGIN =
  process.env.E2E_API_ORIGIN ||
  `http://localhost:${process.env.BACKEND_PORT || 8701}`;
export const API = `${API_ORIGIN}/api/v1.0`;
export const BASE_URL = `http://localhost:${process.env.PORT || 8700}`;

const ROOT_PATH = path.join(__dirname, "/../../../../../..");

export const clearDb = async () => {
  if (!process.env.E2E_CLEAR_DB) {
    return;
  }
  await new Promise((resolve, reject) => {
    exec(`cd ${ROOT_PATH} && make clear-db-e2e`, (error, stdout) =>
      error ? reject(error) : resolve(stdout),
    );
  });
};

export const uniqueId = () =>
  `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 7)}`;

export const uniqueTitle = (prefix = "E2E form") => `${prefix} ${uniqueId()}`;

/** Logs `email` in (a fresh random user by default) through the e2e endpoint. */
export const login = async (
  page: Page,
  email = `e2e-${uniqueId()}@example.org`,
) => {
  await clearDb();
  const response = await page.request.post(`${API}/e2e/user-auth/`, {
    data: { email },
  });
  expect(
    response.ok(),
    "e2e user-auth endpoint (is the backend running in e2e mode?)",
  ).toBe(true);
  return email;
};

// ---------------------------------------------------------------------------------------------
// API helpers (use the cookies of the logged-in page / context)
// ---------------------------------------------------------------------------------------------

export type ApiQuestion = {
  type?: string;
  title: string;
  required?: boolean;
  description?: string;
  config?: Record<string, unknown>;
};

export type ApiForm = {
  id: string;
  slug: string;
  title: string;
  draft_revision: number;
  response_reach: string;
  [key: string]: unknown;
};

const csrfToken = async (context: BrowserContext) => {
  const find = async () =>
    (await context.cookies(API_ORIGIN)).find((c) => c.name === "csrftoken")
      ?.value;
  let token = await find();
  if (!token) {
    // Make sure Django hands out a CSRF cookie.
    await context.request.get(`${API}/users/me/`);
    token = await find();
  }
  return token;
};

export const api = async (
  page: Page,
  method: "GET" | "POST" | "PATCH" | "DELETE",
  url: string,
  options: { data?: unknown; headers?: Record<string, string> } = {},
): Promise<APIResponse> => {
  const token = await csrfToken(page.context());
  const response = await page.context().request.fetch(`${API}/${url}`, {
    method,
    data: options.data,
    headers: {
      ...(token ? { "X-CSRFToken": token } : {}),
      ...options.headers,
    },
  });
  expect(
    response.ok(),
    `${method} ${url} -> ${response.status()} ${await response.text()}`,
  ).toBe(true);
  return response;
};

export const apiCreateQuestion = async (
  page: Page,
  formId: string,
  question: ApiQuestion,
) => {
  const response = await api(page, "POST", `forms/${formId}/questions/`, {
    data: { type: "short_text", config: {}, ...question },
  });
  return response.json();
};

export const apiCreateForm = async (
  page: Page,
  options: { title?: string; questions?: ApiQuestion[] } = {},
): Promise<ApiForm> => {
  const title = options.title ?? uniqueTitle();
  const created = await (
    await api(page, "POST", "forms/", { data: { title } })
  ).json();
  if (options.questions) {
    // The backend creates new forms with one empty short-text question: replace it.
    for (const question of created.questions ?? []) {
      await api(
        page,
        "DELETE",
        `forms/${created.id}/questions/${question.id}/`,
      );
    }
  }
  // Questions are created one after the other so that their positions are deterministic.
  for (const question of options.questions ?? []) {
    await apiCreateQuestion(page, created.id, question);
  }
  return (await api(page, "GET", `forms/${created.id}/`)).json();
};

export const apiPublish = async (
  page: Page,
  formId: string,
): Promise<ApiForm> =>
  (await api(page, "POST", `forms/${formId}/publish/`)).json();

/** PATCH of the form: needs the current draft revision as `If-Match`. */
export const apiPatchForm = async (
  page: Page,
  formId: string,
  patch: Record<string, unknown>,
) => {
  const current = await (await api(page, "GET", `forms/${formId}/`)).json();
  return (
    await api(page, "PATCH", `forms/${formId}/`, {
      data: patch,
      headers: { "If-Match": String(current.draft_revision) },
    })
  ).json();
};

export const apiSetAccepting = async (
  page: Page,
  formId: string,
  accepting: boolean,
) =>
  api(page, "POST", `forms/${formId}/toggle-accepting/`, {
    data: { accepting_responses: accepting },
  });

/** Creates a published form (one required choice question + one text question). */
export const apiCreatePublishedForm = async (
  page: Page,
  options: { title?: string; questions?: ApiQuestion[] } = {},
) => {
  const form = await apiCreateForm(page, {
    title: options.title,
    questions: options.questions ?? [{ title: "Your name" }],
  });
  const published = await apiPublish(page, form.id);
  return { ...form, ...published } as ApiForm;
};

// ---------------------------------------------------------------------------------------------
// Anonymous respondent
// ---------------------------------------------------------------------------------------------

/** A browser context without any session: what a respondent with the link sees. */
export const newAnonymousPage = async (browser: Browser) => {
  const context = await browser.newContext({
    baseURL: BASE_URL,
    locale: "en-US",
    timezoneId: "Europe/Paris",
    viewport: { width: 1280, height: 720 },
  });
  return { context, page: await context.newPage() };
};

// ---------------------------------------------------------------------------------------------
// UI helpers
// ---------------------------------------------------------------------------------------------

/** The editor has two inputs labelled "Form title" (top bar + document header). */
export const topBarTitle = (page: Page) =>
  page.locator(".forms__form-topbar__title");
export const editorTitle = (page: Page) =>
  page.locator(".forms__editor__title");

/** Creates a form with the "New form" button of the explorer and waits for the editor. */
export const createFormFromUi = async (page: Page) => {
  await page.goto("/forms");
  await expect(page.getByRole("heading", { name: "My forms" })).toBeVisible({
    timeout: 15000,
  });
  const created = page.waitForResponse(
    (r) =>
      r.request().method() === "POST" && /\/api\/v1\.0\/forms\/$/.test(r.url()),
  );
  await page
    .locator(".forms__explorer-nav__actions")
    .getByRole("button", { name: "New form" })
    .click();
  const form = (await (await created).json()) as ApiForm;
  await expect(page).toHaveURL(new RegExp(`/forms/${form.id}/edit`));
  await expect(
    page.locator(".forms__editor__add").getByRole("button"),
  ).toBeVisible();
  return form;
};

/**
 * Waits for the editor to have written its draft: drafts are saved ~800ms after the last
 * keystroke, so give the debounce time to start the mutation before looking at the indicator.
 */
export const waitForSaved = async (page: Page) => {
  await page.waitForTimeout(1200);
  await expect(page.getByText("Saving…")).toBeHidden({ timeout: 10000 });
  await expect(page.getByText("Saved", { exact: true })).toBeVisible();
};

/** The "Your form is published" modal that follows a publish from the UI: returns the link it shows. */
export const closePublishedModal = async (page: Page, slug?: string) => {
  const modal = page.getByRole("dialog").filter({
    hasText: "Your form is published",
  });
  await expect(modal).toBeVisible();
  if (slug) {
    await expect(modal.getByRole("textbox")).toHaveValue(
      new RegExp(`/f/${slug}$`),
    );
  }
  await modal.getByRole("button", { name: "Done" }).click();
  await expect(modal).toBeHidden();
};

export const isDraftWrite =
  (method: string, pattern: RegExp) =>
  (r: { url(): string; request(): { method(): string } }) =>
    r.request().method() === method && pattern.test(r.url());

/** Adds a question at the end of the document with the bottom "Add question" menu. */
export const addQuestion = async (page: Page, typeLabel: string) => {
  const created = page.waitForResponse(
    isDraftWrite("POST", /\/forms\/[^/]+\/questions\/$/),
  );
  await page.locator(".forms__editor__add").getByRole("button").click();
  await page.getByRole("menuitem", { name: typeLabel, exact: true }).click();
  await created;
};

export const blocks = (page: Page) => page.locator(".forms__block");

/** Titles of the question blocks, in document order (textarea when active, text otherwise). */
export const blockTitles = (page: Page) =>
  blocks(page).evaluateAll((els) =>
    els.map((el) => {
      const title = el.querySelector(".forms__block__title") as
        HTMLTextAreaElement | HTMLElement | null;
      if (!title) return "";
      const text =
        "value" in title
          ? (title as HTMLTextAreaElement).value
          : title.textContent;
      return (text ?? "").replace(/\*$/, "").trim();
    }),
  );

/** Selects a block by clicking on its title area (shows its inline editing + panel). */
export const selectBlock = async (page: Page, index: number) => {
  await blocks(page).nth(index).locator(".forms__block__head").click();
  await expect(blocks(page).nth(index)).toHaveClass(/forms__block--active/);
};

/** Opens the "..." menu of the active block and clicks `item`. */
export const blockMenu = async (page: Page, index: number, item: string) => {
  await selectBlock(page, index);
  await blocks(page)
    .nth(index)
    .getByRole("button", { name: "Question actions" })
    .click();
  await page.getByRole("menuitem", { name: item, exact: true }).click();
};

export const respondUrl = (slug: string) => `/f/${slug}`;

/**
 * The "Accepting responses" switch: its native checkbox is visually hidden, so act on the
 * visible label wrapping it (clicking it toggles the checkbox).
 */
export const acceptingSwitch = (page: Page) =>
  page.locator("label").filter({ has: page.getByLabel("Accepting responses") });
