import { expect, test } from "@playwright/test";

import {
  addQuestion,
  ApiForm,
  blocks,
  createFormFromUi,
  editorTitle,
  closePublishedModal,
  isDraftWrite,
  login,
  newAnonymousPage,
  uniqueTitle,
  waitForSaved,
} from "./utils-forms";

const SHOTS = process.env.SHOTS_DIR;

test("number, rating and time questions: build, answer with the keyboard, read the results", async ({
  page,
  browser,
}) => {
  const title = uniqueTitle("Everyday types");
  await login(page);
  await createFormFromUi(page);
  await editorTitle(page).fill(title);

  // The default empty short answer becomes the number question through the type picker.
  await blocks(page).first().click();
  await page.getByLabel("Question title").fill("Guests");
  await page.getByRole("combobox", { name: "Type" }).click();
  await page.getByRole("option", { name: "Number", exact: true }).click();
  await page.getByLabel("Minimum").fill("0");
  await page.getByLabel("Maximum").fill("20");
  await page.getByLabel("Decimals").fill("1");
  await waitForSaved(page);

  await addQuestion(page, "Rating");
  await page.getByLabel("Question title").fill("How was it?");
  await waitForSaved(page);

  await addQuestion(page, "Time");
  await page.getByLabel("Question title").fill("Arrival");
  await page.getByLabel("Earliest").fill("08:00");
  await page.getByLabel("Latest").fill("22:00");
  await waitForSaved(page);
  await expect(blocks(page)).toHaveCount(3);
  if (SHOTS) {
    await page.screenshot({ path: `${SHOTS}/editor.png` });
  }

  const published = page.waitForResponse(
    isDraftWrite("POST", /\/forms\/[^/]+\/publish\/$/),
  );
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  const form = (await (await published).json()) as ApiForm;
  await closePublishedModal(page, form.slug);

  // --- Respond ------------------------------------------------------------------------------
  const { context, page: visitor } = await newAnonymousPage(browser);
  await visitor.goto(`/f/${form.slug}`);
  const guests = visitor.getByLabel("Guests");
  await expect(guests).toHaveAttribute("inputmode", "decimal");
  await guests.fill("abc");
  await visitor.getByRole("button", { name: "Submit" }).click();
  await expect(visitor.getByText("Enter a number")).toBeVisible();
  await guests.fill("2,5");

  // Rating: reach the group with the keyboard, then pick with the arrows.
  const stars = visitor.getByRole("radio", { name: /of 5$/ });
  await expect(stars).toHaveCount(5);
  await stars.first().focus();
  await visitor.keyboard.press("ArrowRight");
  await visitor.keyboard.press("ArrowRight");
  await expect(visitor.getByRole("radio", { name: "3 of 5" })).toBeChecked();
  await visitor.getByLabel("Arrival").fill("09:30");
  if (SHOTS) {
    await visitor.screenshot({ path: `${SHOTS}/respond.png`, fullPage: true });
  }
  await visitor.getByRole("button", { name: "Submit" }).click();
  await expect(
    visitor.getByText("Your response has been recorded"),
  ).toBeVisible();
  await context.close();

  // --- Results ------------------------------------------------------------------------------
  await page.getByRole("tab", { name: /^Responses/ }).click();
  const card = page.locator(".forms__summary-card");
  await expect(card.filter({ hasText: "Guests" })).toContainText("2.5");
  await expect(card.filter({ hasText: "How was it?" })).toContainText("3");
  await expect(card.filter({ hasText: "Arrival" })).toContainText("09:30");
  if (SHOTS) {
    await page.screenshot({ path: `${SHOTS}/summary.png`, fullPage: true });
  }
  await page.getByRole("tab", { name: "Table", exact: true }).click();
  await expect(page.getByRole("cell", { name: "3/5" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "2.5" })).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    (async () => {
      await page.getByRole("button", { name: "Export" }).click();
      await page.getByRole("menuitem", { name: "Excel (.xlsx)" }).click();
    })(),
  ]);
  expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
});
