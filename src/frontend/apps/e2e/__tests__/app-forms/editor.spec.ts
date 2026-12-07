import { expect, test } from "@playwright/test";

import {
  api,
  apiCreateForm,
  blockMenu,
  blocks,
  blockTitles,
  isDraftWrite,
  login,
  selectBlock,
} from "./utils-forms";

const threeQuestions = [
  { title: "Alpha" },
  { title: "Bravo" },
  { title: "Charlie" },
];

test.describe("editor", () => {
  test("moves a question up and down with the block menu, and keeps the order after reload", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);
    expect(await blockTitles(page)).toEqual(["Alpha", "Bravo", "Charlie"]);

    // Bravo moves up -> Bravo, Alpha, Charlie
    let reordered = page.waitForResponse(
      isDraftWrite("POST", /\/questions\/reorder\/$/),
    );
    await blockMenu(page, 1, "Move up");
    await reordered;
    await expect
      .poll(() => blockTitles(page))
      .toEqual(["Bravo", "Alpha", "Charlie"]);

    // Alpha (now second) moves down -> Bravo, Charlie, Alpha
    reordered = page.waitForResponse(
      isDraftWrite("POST", /\/questions\/reorder\/$/),
    );
    await blockMenu(page, 1, "Move down");
    await reordered;
    await expect
      .poll(() => blockTitles(page))
      .toEqual(["Bravo", "Charlie", "Alpha"]);

    await page.reload();
    await expect(blocks(page)).toHaveCount(3);
    expect(await blockTitles(page)).toEqual(["Bravo", "Charlie", "Alpha"]);
  });

  test("duplicates a question and persists the copy", async ({ page }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);

    const duplicated = page.waitForResponse(
      isDraftWrite("POST", /\/questions\/[^/]+\/duplicate\/$/),
    );
    await blockMenu(page, 0, "Duplicate");
    await duplicated;
    await expect(blocks(page)).toHaveCount(4);

    await page.reload();
    await expect(blocks(page)).toHaveCount(4);
    const titles = await blockTitles(page);
    expect(titles.filter((t) => t.includes("Alpha"))).toHaveLength(2);
    expect(titles).toContain("Bravo");
    expect(titles).toContain("Charlie");
  });

  test("deletes a question and persists the deletion", async ({ page }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);

    // No confirmation while the form has no response.
    const deleted = page.waitForResponse(
      isDraftWrite("DELETE", /\/questions\/[^/]+\/$/),
    );
    await blockMenu(page, 1, "Delete");
    await deleted;
    await expect(blocks(page)).toHaveCount(2);

    await page.reload();
    await expect(blocks(page)).toHaveCount(2);
    expect(await blockTitles(page)).toEqual(["Alpha", "Charlie"]);
  });

  test("changes the type of a question from the properties panel", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, {
      questions: [{ title: "Tell us more" }],
    });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(1);
    await expect(page.getByText("Short answer text")).toBeVisible();

    await selectBlock(page, 0);
    const patched = page.waitForResponse(
      isDraftWrite("PATCH", /\/questions\/[^/]+\/$/),
    );
    await page.getByRole("combobox", { name: /Type/ }).click();
    await page.getByRole("option", { name: "Paragraph" }).click();
    await patched;
    await expect(page.getByText("Long answer text")).toBeVisible();

    await page.reload();
    await expect(blocks(page)).toHaveCount(1);
    await expect(page.getByText("Long answer text")).toBeVisible();
    // Source of truth: the draft in the API.
    const saved = await (await api(page, "GET", `forms/${form.id}/`)).json();
    expect(saved.questions[0].type).toBe("long_text");
  });

  test("edits a question title and keeps it after reload", async ({ page }) => {
    await login(page);
    const form = await apiCreateForm(page, {
      questions: [{ title: "Old title" }],
    });
    await page.goto(`/forms/${form.id}/edit`);
    await selectBlock(page, 0);

    const patched = page.waitForResponse(
      isDraftWrite("PATCH", /\/questions\/[^/]+\/$/),
    );
    await page.getByLabel("Question title").fill("New title");
    await patched;

    await page.reload();
    expect(await blockTitles(page)).toEqual(["New title"]);
  });
});
