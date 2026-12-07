import { expect, test } from "@playwright/test";

import {
  apiCreatePublishedForm,
  apiCreateQuestion,
  apiCreateForm,
  login,
  newAnonymousPage,
  uniqueId,
  uniqueTitle,
  isDraftWrite,
  acceptingSwitch,
} from "./utils-forms";

test.describe("respond page states", () => {
  test("shows the closed message once the author stops accepting responses (Responses tab toggle)", async ({
    page,
    browser,
  }) => {
    await login(page);
    const title = uniqueTitle("Closing form");
    const form = await apiCreatePublishedForm(page, { title });

    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await expect(visitor.getByRole("button", { name: "Submit" })).toBeVisible();

    // Author closes the form from the Responses tab.
    await page.goto(`/forms/${form.id}/responses`);
    const toggled = page.waitForResponse(
      isDraftWrite("POST", /\/toggle-accepting\/$/),
    );
    await acceptingSwitch(page).click();
    await toggled;

    await visitor.reload();
    await expect(
      visitor.getByText("This form is no longer accepting responses"),
    ).toBeVisible();
    await expect(visitor.getByRole("button", { name: "Submit" })).toHaveCount(
      0,
    );

    // Re-opening makes the form available again.
    const reopened = page.waitForResponse(
      isDraftWrite("POST", /\/toggle-accepting\/$/),
    );
    await acceptingSwitch(page).click();
    await reopened;
    await visitor.reload();
    await expect(visitor.getByRole("button", { name: "Submit" })).toBeVisible();
    await context.close();
  });

  test("shows the custom closed message set in Settings", async ({
    page,
    browser,
  }) => {
    await login(page);
    const message = `Back next week ${uniqueId()}`;
    const form = await apiCreatePublishedForm(page);
    await page.goto(`/forms/${form.id}/settings`);

    // The closed message is saved on blur / after a pause.
    const saved = page.waitForResponse(
      isDraftWrite("PATCH", /\/api\/v1\.0\/forms\/[^/]+\/$/),
    );
    await page.getByLabel("Message when closed").fill(message);
    await page.getByLabel("Message when closed").blur();
    await saved;

    const toggled = page.waitForResponse(
      isDraftWrite("POST", /\/toggle-accepting\/$/),
    );
    await acceptingSwitch(page).click();
    await toggled;

    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await expect(visitor.getByText(message)).toBeVisible();
    await context.close();
  });

  test("shows a not found page for an unknown slug", async ({ browser }) => {
    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/does-not-exist-${uniqueId()}`);
    await expect(
      visitor.getByRole("heading", { name: "This form does not exist" }),
    ).toBeVisible();
    await expect(
      visitor.getByText("Check the link, or ask its author for a new one."),
    ).toBeVisible();
    await context.close();
  });

  test("a draft (never published) form is not found by its slug", async ({
    page,
    browser,
  }) => {
    await login(page);
    const form = await apiCreateForm(page, {
      questions: [{ title: "Hidden" }],
    });
    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await expect(
      visitor.getByRole("heading", { name: "This form does not exist" }),
    ).toBeVisible();
    await context.close();
  });

  test("a republished form shows the new question to respondents", async ({
    page,
    browser,
  }) => {
    await login(page);
    const form = await apiCreatePublishedForm(page, {
      questions: [{ title: "First question" }],
    });
    const { context, page: visitor } = await newAnonymousPage(browser);

    await visitor.goto(`/f/${form.slug}`);
    await expect(visitor.getByLabel("First question")).toBeVisible();
    await expect(visitor.getByLabel("Second question")).toHaveCount(0);

    // Unpublished edit: respondents still see the published version.
    await apiCreateQuestion(page, form.id, { title: "Second question" });
    await visitor.reload();
    await expect(visitor.getByLabel("First question")).toBeVisible();
    await expect(visitor.getByLabel("Second question")).toHaveCount(0);

    // Republish from the UI: respondents now see both.
    await page.goto(`/forms/${form.id}/edit`);
    await expect(page.getByText("Unpublished changes")).toBeVisible();
    const published = page.waitForResponse(
      isDraftWrite("POST", /\/publish\/$/),
    );
    await page.getByRole("button", { name: "Publish changes" }).click();
    await published;

    await visitor.reload();
    await expect(visitor.getByLabel("First question")).toBeVisible();
    await expect(visitor.getByLabel("Second question")).toBeVisible();
    await context.close();
  });
});
