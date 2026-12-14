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

  test("deletes a question at once and persists the deletion when the undo toast is gone", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);

    // No confirmation: the block goes away and the API call waits for the toast to close.
    const deleted = page.waitForResponse(
      isDraftWrite("DELETE", /\/questions\/[^/]+\/$/),
    );
    await blockMenu(page, 1, "Delete");
    await expect(blocks(page)).toHaveCount(2);
    await expect(page.getByText("Question deleted")).toBeVisible();
    await deleted;

    await page.reload();
    await expect(blocks(page)).toHaveCount(2);
    expect(await blockTitles(page)).toEqual(["Alpha", "Charlie"]);
  });

  test("undoes a deletion from the toast", async ({ page }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);

    let deleteCalls = 0;
    page.on("request", (request) => {
      if (request.method() === "DELETE" && /\/questions\//.test(request.url())) {
        deleteCalls += 1;
      }
    });
    await blockMenu(page, 1, "Delete");
    await expect(blocks(page)).toHaveCount(2);
    await page.getByRole("button", { name: "Undo" }).click();
    expect(await blockTitles(page)).toEqual(["Alpha", "Bravo", "Charlie"]);
    await expect(blocks(page).nth(1)).toHaveClass(/forms__block--active/);

    await page.reload();
    await expect(blocks(page)).toHaveCount(3);
    expect(deleteCalls).toBe(0);
  });

  test("edits options with the keyboard: Enter inserts below, Backspace removes an empty one, a multi-line paste adds one per line", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, {
      questions: [
        {
          title: "Pick",
          type: "single_choice",
          config: {
            options: [
              { id: "a", label: "A" },
              { id: "b", label: "B" },
            ],
          },
        },
      ],
    });
    await page.goto(`/forms/${form.id}/edit`);
    await selectBlock(page, 0);
    const option = (n: number) => page.getByLabel(`Option ${n}`, { exact: true });
    const labels = () =>
      page
        .locator(".forms__choice-editor input")
        .evaluateAll((els) => els.map((el) => (el as HTMLInputElement).value));

    // Enter in the first option inserts a new one right below it, its label selected.
    await option(1).click();
    await page.keyboard.press("Enter");
    await page.keyboard.type("Between");
    await expect.poll(labels).toEqual(["A", "Between", "B"]);

    // Emptying it and pressing Backspace once more removes it, caret back in "A".
    await page.keyboard.press("ControlOrMeta+a");
    await page.keyboard.press("Backspace");
    await page.keyboard.press("Backspace");
    await expect.poll(labels).toEqual(["A", "B"]);
    await expect(option(1)).toBeFocused();

    // A paste of several lines fills this option and adds the others below.
    await option(2).fill("");
    await option(2).evaluate((input) => {
      const data = new DataTransfer();
      data.setData("text/plain", "- Red\n- Green\n\n- Blue");
      input.dispatchEvent(
        new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }),
      );
    });
    await expect.poll(labels).toEqual(["A", "Red", "Green", "Blue"]);
    await expect(option(4)).toBeFocused();
  });

  test("navigates questions with Escape and the arrow keys", async ({ page }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await selectBlock(page, 0);
    await page.getByLabel("Question title").click();

    // First Escape leaves the title, the question stays selected.
    await page.keyboard.press("Escape");
    await expect(page.getByLabel("Question title")).not.toBeFocused();
    await expect(blocks(page).nth(0)).toHaveClass(/forms__block--active/);

    await page.keyboard.press("ArrowDown");
    await expect(blocks(page).nth(1)).toHaveClass(/forms__block--active/);
    await page.keyboard.press("ArrowDown");
    await expect(blocks(page).nth(2)).toHaveClass(/forms__block--active/);
    await page.keyboard.press("ArrowUp");
    await expect(blocks(page).nth(1)).toHaveClass(/forms__block--active/);

    // Second Escape deselects.
    await page.keyboard.press("Escape");
    await expect(page.locator(".forms__block--active")).toHaveCount(0);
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
    await expect(blocks(page)).toHaveCount(1);
    expect(await blockTitles(page)).toEqual(["New title"]);
  });

  test("inserts a question between two blocks and with Alt+Enter, cursor in its title", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, { questions: threeQuestions });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(3);

    // The second insert point sits between Alpha and Bravo.
    await page
      .getByRole("button", { name: "Insert a question here" })
      .nth(1)
      .click();
    await page.getByRole("menuitem", { name: "Paragraph" }).click();
    await expect(blocks(page)).toHaveCount(4);
    await expect(page.getByLabel("Question title")).toBeFocused();
    await page.keyboard.type("Inserted");

    await page.keyboard.press("Alt+Enter");
    await expect(blocks(page)).toHaveCount(5);
    await expect(page.getByLabel("Question title")).toHaveValue("");
    await expect(page.getByLabel("Question title")).toBeFocused();
    await page.keyboard.type("Next");

    await expect
      .poll(() => blockTitles(page))
      .toEqual(["Alpha", "Inserted", "Next", "Bravo", "Charlie"]);
  });

  test("outline lists the questions, scrolls to and selects a block on click, and follows the scroll", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 700 });
    await login(page);
    const form = await apiCreateForm(page, {
      questions: Array.from({ length: 12 }, (_, i) => ({
        title: `Question ${i + 1}`,
        type: "long_text",
      })),
    });
    await page.goto(`/forms/${form.id}/edit`);
    await expect(blocks(page)).toHaveCount(12);

    const outline = page.getByRole("navigation", { name: "Form outline" });
    await expect(outline).toBeVisible();
    const links = outline.getByRole("button");
    await expect(outline.locator(".forms__outline__link")).toHaveCount(12);
    await expect(links.filter({ hasText: "Question 12" })).toBeVisible();
    await expect(outline.locator('[aria-current="location"]')).toContainText(
      "Question 1",
    );

    await outline
      .locator(".forms__outline__link", { hasText: "Question 12" })
      .click();
    await expect(blocks(page).nth(11)).toHaveClass(/forms__block--active/);
    await expect(blocks(page).nth(11)).toBeInViewport();
    await expect(outline.locator('[aria-current="location"]')).toContainText(
      "Question 12",
    );

    // Deselect, then scroll back to the top: the highlight follows the scroll.
    await page.mouse.move(640, 400);
    await page.mouse.wheel(0, -5000);
    await expect(outline.locator('[aria-current="location"]')).toContainText(
      "Question 1",
    );

    // Hide / show, persisted.
    await outline.getByRole("button", { name: "Hide the outline" }).click();
    await expect(outline).toBeHidden();
    await page.reload();
    await expect(blocks(page)).toHaveCount(12);
    await expect(outline).toBeHidden();
    await page.getByRole("button", { name: "Show the outline" }).click();
    await expect(outline).toBeVisible();
  });
});
