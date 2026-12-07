import { expect, test } from "@playwright/test";

import { keyCloakSignIn } from "./utils-common";

test("logs in from the home page and lands on my forms", async ({ page }) => {
  await page.goto("/");

  await keyCloakSignIn(page, "forms", "forms");

  await expect(page).toHaveURL(/\/forms$/);
  await expect(
    page.getByRole("button", { name: "Open user menu" }),
  ).toBeVisible({ timeout: 10000 });
  await expect(page.getByRole("heading", { name: "My forms" })).toBeVisible();
});

test("sends anonymous visitors of my forms to the 401 page", async ({
  page,
}) => {
  await page.goto("/forms");

  await expect(page).toHaveURL(/\/401$/);
  await expect(
    page.getByText("You need to be logged in to access this page."),
  ).toBeVisible({ timeout: 15000 });
});
