import { expect, Page, test } from "@playwright/test";

import {
  apiCreateForm,
  createFormFromUi,
  isDraftWrite,
  login,
  topBarTitle,
  uniqueTitle,
} from "./utils-forms";

const row = (page: Page, title: string) =>
  page.getByRole("row", { name: new RegExp(title) });

const openRowMenu = async (page: Page, title: string, item: string) => {
  await page.getByRole("button", { name: `Actions for ${title}` }).click();
  await page.getByRole("menuitem", { name: item, exact: true }).click();
};

test.describe("explorer", () => {
  test("a form created from the UI appears in My forms", async ({ page }) => {
    await login(page);
    const title = uniqueTitle("Listed form");
    await createFormFromUi(page);

    const renamed = page.waitForResponse(
      isDraftWrite("PATCH", /\/api\/v1\.0\/forms\/[^/]+\/$/),
    );
    await topBarTitle(page).fill(title);
    await topBarTitle(page).press("Enter");
    await renamed;

    await page.getByRole("link", { name: "My forms" }).first().click();
    await expect(page).toHaveURL(/\/forms$/);
    await expect(row(page, title)).toBeVisible();
    await expect(row(page, title)).toContainText("Draft");
  });

  test("favourites a form and finds it under Favorites", async ({ page }) => {
    await login(page);
    const title = uniqueTitle("Fav form");
    await apiCreateForm(page, { title });
    await page.goto("/forms");
    await expect(row(page, title)).toBeVisible();

    const favorited = page.waitForResponse(
      isDraftWrite("POST", /\/favorite\/$/),
    );
    await openRowMenu(page, title, "Add to favorites");
    await favorited;

    await page
      .getByRole("navigation", { name: "Forms navigation" })
      .getByRole("link", { name: "Favorites" })
      .click();
    await expect(page).toHaveURL(/scope=favorites/);
    await expect(
      page.getByRole("heading", { name: "Favorites" }),
    ).toBeVisible();
    await expect(row(page, title)).toBeVisible();

    // Un-favourite: it leaves the list.
    const removed = page.waitForResponse(
      isDraftWrite("DELETE", /\/favorite\/$/),
    );
    await openRowMenu(page, title, "Remove from favorites");
    await removed;
    await expect(row(page, title)).toHaveCount(0);
  });

  test("duplicates a form", async ({ page }) => {
    await login(page);
    const title = uniqueTitle("Dup form");
    await apiCreateForm(page, { title, questions: [{ title: "Q1" }] });
    await page.goto("/forms");
    await expect(row(page, title)).toHaveCount(1);

    const duplicated = page.waitForResponse(
      isDraftWrite("POST", /\/duplicate\/$/),
    );
    await openRowMenu(page, title, "Duplicate");
    await duplicated;
    // The copy opens in the editor, with the copied question.
    await expect(page).toHaveURL(/\/forms\/[^/]+\/edit/);
    await expect(page.locator(".forms__block")).toHaveCount(1);

    await page.goto("/forms");
    // Original + copy ("Copy of <title>").
    await expect(row(page, title)).toHaveCount(2);
  });

  test("deletes a form after confirmation", async ({ page }) => {
    await login(page);
    const title = uniqueTitle("Doomed form");
    await apiCreateForm(page, { title });
    await page.goto("/forms");
    await expect(row(page, title)).toBeVisible();

    // Cancelling keeps the form.
    await openRowMenu(page, title, "Delete");
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("Delete this form?")).toBeVisible();
    await expect(dialog).toContainText(title);
    await dialog.getByRole("button", { name: "Cancel" }).click();
    await expect(dialog).toBeHidden();
    await expect(row(page, title)).toBeVisible();

    // Confirming removes it.
    await openRowMenu(page, title, "Delete");
    const deleted = page.waitForResponse(
      isDraftWrite("DELETE", /\/api\/v1\.0\/forms\/[^/]+\/$/),
    );
    await page
      .getByRole("dialog")
      .getByRole("button", { name: "Delete" })
      .click();
    await deleted;
    await expect(row(page, title)).toHaveCount(0);

    await page.reload();
    await expect(row(page, title)).toHaveCount(0);
  });

  test("switches to the grid view and shows the info panel", async ({
    page,
  }) => {
    await login(page);
    const title = uniqueTitle("Grid form");
    await apiCreateForm(page, { title });
    await page.goto("/forms");
    await expect(row(page, title)).toBeVisible();

    // Grid view: cards instead of rows, kept after a reload.
    const gridButton = page.getByRole("button", { name: "Grid view" });
    await gridButton.click();
    await expect(gridButton).toHaveAttribute("aria-pressed", "true");
    const card = page.locator(".forms__card", { hasText: title });
    await expect(card).toBeVisible();
    await expect(card).toContainText("Draft");
    await page.reload();
    await expect(
      page.locator(".forms__card", { hasText: title }),
    ).toBeVisible();

    // The card menu reuses the row actions.
    await page.getByRole("button", { name: `Actions for ${title}` }).click();
    await expect(
      page.getByRole("menuitem", { name: "Duplicate", exact: true }),
    ).toBeVisible();
    await page.keyboard.press("Escape");

    // Info panel: empty first, then the selected form.
    await page
      .getByRole("button", { name: "Show or hide information" })
      .click();
    const panel = page.getByRole("complementary", {
      name: "Form information",
    });
    await expect(panel).toContainText("Select a form to see its details.");
    await card.click();
    await expect(panel.getByRole("heading", { name: title })).toBeVisible();
    await expect(panel).toContainText("Draft");
    await expect(panel).toContainText("Owner");
    await expect(page).toHaveURL(/\/forms$/);

    // The selection survives the switch to the list; double-click opens the form.
    await page.getByRole("button", { name: "List view" }).click();
    await expect(row(page, title)).toHaveAttribute("aria-selected", "true");
    await row(page, title).dblclick();
    await expect(page).toHaveURL(/\/forms\/[^/]+\/edit/);

    // The panel stays closed once closed.
    await page.goto("/forms");
    await expect(panel).toBeVisible();
    await panel.getByRole("button", { name: "Close" }).click();
    await expect(panel).toBeHidden();
  });
});
