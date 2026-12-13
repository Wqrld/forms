import { expect, test } from "@playwright/test";

import {
  addQuestion,
  ApiForm,
  blocks,
  editorTitle,
  closePublishedModal,
  isDraftWrite,
  login,
  newAnonymousPage,
  uniqueTitle,
  waitForSaved,
  createFormFromUi,
} from "./utils-forms";

test("author builds and publishes a form, a visitor responds, the author reads the answers", async ({
  page,
  browser,
}) => {
  const title = uniqueTitle("MVP form");
  await login(page);

  // --- Create + edit (all through the UI) ---------------------------------------------------
  const created = await createFormFromUi(page);

  await editorTitle(page).fill(title);

  // First question: the empty short answer that every new form starts with.
  await blocks(page).first().click();
  const questionTitle = page.getByLabel("Question title");
  await expect(questionTitle).toBeVisible();
  await questionTitle.fill("Your name");

  // Second question: single choice, two options, required.
  await addQuestion(page, "Multiple choice");
  await page.getByLabel("Question title").fill("Favourite colour");
  await page.getByLabel("Option 1", { exact: true }).fill("Red");
  await page.getByRole("button", { name: "Add option" }).click();
  await page.getByLabel("Option 2", { exact: true }).fill("Blue");
  // The native checkbox of the switch is visually hidden: click its visible label. The block
  // footer has the same switch, so scope it to the properties panel.
  const panel = page.getByRole("complementary", { name: "Question" });
  await panel
    .locator("label")
    .filter({ has: panel.getByLabel("Required") })
    .click();
  await expect(panel.getByLabel("Required")).toBeChecked();

  await waitForSaved(page);
  await expect(blocks(page)).toHaveCount(2);

  // --- Publish ------------------------------------------------------------------------------
  const published = page.waitForResponse(
    isDraftWrite("POST", /\/forms\/[^/]+\/publish\/$/),
  );
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  const form = (await (await published).json()) as ApiForm;
  expect(form.slug).toBeTruthy();
  expect(form.id).toBe(created.id);
  // The published modal shows the respond link; once closed, Send is available.
  await closePublishedModal(page, form.slug);
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();

  // --- Respond as an anonymous visitor (default response_reach is "public") ------------------
  const { context, page: visitor } = await newAnonymousPage(browser);
  await visitor.goto(`/f/${form.slug}`);
  await expect(
    visitor.getByRole("heading", { name: title, level: 1 }),
  ).toBeVisible();

  // Required validation on an empty submit.
  await visitor.getByRole("button", { name: "Submit" }).click();
  await expect(
    visitor.getByText("1 question needs your attention"),
  ).toBeVisible();
  await expect(visitor.getByText("This question is required")).toBeVisible();

  await visitor.getByLabel("Your name").fill("Alice Example");
  await visitor.getByRole("radio", { name: "Blue" }).check();
  await visitor.getByRole("button", { name: "Submit" }).click();
  await expect(
    visitor.getByText("Your response has been recorded"),
  ).toBeVisible();
  await expect(
    visitor.getByRole("button", { name: "Submit another response" }),
  ).toBeVisible();
  await context.close();

  // --- Read the responses as the author -----------------------------------------------------
  await page.getByRole("tab", { name: /^Responses/ }).click();
  await expect(page).toHaveURL(new RegExp(`/forms/${form.id}/responses`));
  await expect(page.getByRole("heading", { name: "1 response" })).toBeVisible();

  // Summary (default view): one card per question, with the option counts.
  const colourCard = page
    .locator(".forms__summary-card")
    .filter({ hasText: "Favourite colour" });
  await expect(colourCard).toContainText("1 answer");
  await expect(
    colourCard.locator("li").filter({ hasText: "Blue" }),
  ).toContainText("1 (100%)");
  await expect(
    colourCard.locator("li").filter({ hasText: "Red" }),
  ).toContainText("0 (0%)");
  await expect(
    page.locator(".forms__summary-card").filter({ hasText: "Your name" }),
  ).toContainText("Alice Example");

  // Table view.
  await page.getByRole("tab", { name: "Table", exact: true }).click();
  await expect(
    page.getByRole("columnheader", { name: "Your name" }),
  ).toBeVisible();
  await expect(page.getByRole("cell", { name: "Alice Example" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Blue" })).toBeVisible();

  // Individual view: a row click opens that response, with the answers as the respondent gave them.
  await page.getByRole("cell", { name: "Alice Example" }).click();
  await expect(page.getByRole("tab", { name: "Individual" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(
    page.getByRole("heading", { name: "Response #1" }),
  ).toBeVisible();
  await expect(page.getByText("1 of 1")).toBeVisible();
  await expect(
    page.locator(".forms__responses__card").filter({ hasText: "Your name" }),
  ).toContainText("Alice Example");
  await expect(
    page.getByRole("button", { name: "Older response" }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Newer response" }),
  ).toBeDisabled();

  // CSV export triggers a download with the answers.
  await page.getByRole("button", { name: "Export" }).click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("menuitem", { name: "CSV (.csv)" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/\.csv$/);
  const filePath = await download.path();
  const content = (await import("fs")).readFileSync(filePath!, "utf-8");
  expect(content).toContain("Alice Example");
  expect(content).toContain("Blue");
});
