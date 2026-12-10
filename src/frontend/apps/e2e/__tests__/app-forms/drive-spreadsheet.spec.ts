import { expect, Page, test } from "@playwright/test";

import {
  api,
  apiCreatePublishedForm,
  login,
  newAnonymousPage,
} from "./utils-forms";

const openResponses = async (page: Page, formId: string) => {
  await page.goto(`/forms/${formId}/responses`);
  await expect(page.getByRole("heading", { name: /response/ })).toBeVisible();
};

/** Starts from a user that has not connected Drive (the connection persists in the e2e DB). */
const disconnectDrive = async (page: Page) => {
  const response = await api(page, "DELETE", "drive/connection/").catch(
    () => null,
  );
  expect(response).not.toBeNull();
};

test.describe("drive spreadsheet card", () => {
  test("connects Drive, creates, syncs, opens and unlinks the spreadsheet", async ({
    page,
    browser,
  }) => {
    await login(page);
    await disconnectDrive(page);
    const form = await apiCreatePublishedForm(page);

    // One response from a visitor.
    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await visitor.getByLabel("Your name").fill("Alice Example");
    await visitor.getByRole("button", { name: "Submit" }).click();
    await expect(
      visitor.getByText("Your response has been recorded"),
    ).toBeVisible();
    await context.close();

    await openResponses(page, form.id);
    const card = page.locator(".forms__drive");
    await expect(
      card.getByText("Send responses to a spreadsheet in Drive"),
    ).toBeVisible();

    // Connect: the fake mode connects at once and redirects back to the page.
    await card.getByRole("button", { name: "Connect Drive" }).click();
    await expect(page).toHaveURL(new RegExp(`/forms/${form.id}/responses`));
    await expect(
      card.getByRole("button", { name: "Create spreadsheet" }),
    ).toBeVisible();

    // Create an OpenDocument spreadsheet.
    await card.getByRole("button", { name: "Create spreadsheet" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByRole("radio", { name: /OpenDocument/ }).check();
    const created = page.waitForResponse(
      (r) =>
        r.request().method() === "POST" &&
        /\/drive-spreadsheet\/$/.test(r.url()),
    );
    await dialog.getByRole("button", { name: "Create spreadsheet" }).click();
    expect((await created).ok()).toBe(true);
    await expect(dialog).toBeHidden();
    await expect(card.getByRole("status")).toContainText("Synced", {
      timeout: 30000,
    });
    await expect(card).toContainText(`${form.title} (responses).ods`);

    // Open in Drive: in the fake mode the link serves the file.
    const open = card.getByRole("link", { name: "Open in Drive" });
    await expect(open).toBeVisible();
    const file = await page
      .context()
      .request.get((await open.getAttribute("href"))!);
    expect(file.ok()).toBe(true);
    expect(file.headers()["content-disposition"] ?? "").toMatch(/\.ods/);
    // An .ods is a zip archive.
    expect((await file.body()).subarray(0, 2).toString()).toBe("PK");

    // Sync now.
    const synced = page.waitForResponse(
      (r) =>
        r.request().method() === "POST" &&
        /\/drive-spreadsheet\/sync\/$/.test(r.url()),
    );
    await card.getByRole("button", { name: "Spreadsheet options" }).click();
    await page.getByRole("menuitem", { name: "Sync now" }).click();
    expect((await synced).ok()).toBe(true);
    await expect(card.getByRole("status")).toContainText("Synced", {
      timeout: 30000,
    });

    // Unlink, with a confirmation.
    await card.getByRole("button", { name: "Spreadsheet options" }).click();
    await page.getByRole("menuitem", { name: "Unlink spreadsheet" }).click();
    const confirm = page.getByRole("dialog");
    await expect(confirm.getByText("Unlink the spreadsheet?")).toBeVisible();
    await confirm.getByRole("button", { name: "Cancel" }).click();
    await expect(confirm).toBeHidden();
    await expect(card.getByRole("status")).toBeVisible();

    await card.getByRole("button", { name: "Spreadsheet options" }).click();
    await page.getByRole("menuitem", { name: "Unlink spreadsheet" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Yes" }).click();
    await expect(page.getByText("Spreadsheet unlinked")).toBeVisible();
    // Still connected: the card offers to create a new spreadsheet.
    await expect(
      card.getByRole("button", { name: "Create spreadsheet" }),
    ).toBeVisible();
    await expect(card.getByRole("status")).toHaveCount(0);
  });

  test("shows the error of a failed Drive connection and clears the URL", async ({
    page,
  }) => {
    await login(page);
    const form = await apiCreatePublishedForm(page);

    await page.goto(
      `/forms/${form.id}/responses?drive_error=drive_wrong_account`,
    );
    await expect(
      page.getByText(
        "You signed in to Drive with a different account than the one used for Forms.",
      ),
    ).toBeVisible();
    await expect(page).not.toHaveURL(/drive_error/);
    await expect(page).toHaveURL(new RegExp(`/forms/${form.id}/responses`));
  });
});
