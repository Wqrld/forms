import { expect, test } from "@playwright/test";

import {
  apiCreatePublishedForm,
  isDraftWrite,
  login,
  newAnonymousPage,
} from "./utils-forms";

const patchForm = (page: import("@playwright/test").Page) =>
  page.waitForResponse(isDraftWrite("PATCH", /\/api\/v1\.0\/forms\/[^/]+\/$/));

test.describe("schedule and response limit", () => {
  test("a form that is not open yet says when it opens, then opens when the date is cleared", async ({
    page,
    browser,
  }) => {
    await login(page);
    const form = await apiCreatePublishedForm(page);
    await page.goto(`/forms/${form.id}/settings`);

    const opensAt = page.getByLabel("Accept responses from");
    const saved = patchForm(page);
    await opensAt.fill("2099-01-12T09:00");
    await opensAt.blur();
    expect((await saved).ok()).toBe(true);
    await expect(page.getByText("Right now: Opens")).toBeVisible();

    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await expect(visitor.getByText("This form opens on")).toBeVisible();
    await expect(visitor.getByText("Jan 12")).toBeVisible();
    await expect(visitor.getByRole("button", { name: "Submit" })).toHaveCount(
      0,
    );

    // The author sees the date in the status badge of the tabs.
    await page.goto(`/forms/${form.id}/responses`);
    await expect(page.getByText(/Opens .*Jan 12/).first()).toBeVisible();

    await page.goto(`/forms/${form.id}/settings`);
    const cleared = patchForm(page);
    await page.getByRole("button", { name: "Clear" }).first().click();
    expect((await cleared).ok()).toBe(true);
    await visitor.reload();
    await expect(visitor.getByRole("button", { name: "Submit" })).toBeVisible();
    await context.close();
  });

  test("a form closes once it reached its limit of responses", async ({
    page,
    browser,
  }) => {
    await login(page);
    const form = await apiCreatePublishedForm(page);
    await page.goto(`/forms/${form.id}/settings`);

    const enabled = patchForm(page);
    await page
      .locator("label")
      .filter({ has: page.getByLabel("Limit the number of responses") })
      .click();
    await enabled;
    const limit = page.getByLabel("Maximum number of responses");
    const saved = patchForm(page);
    await limit.fill("1");
    await limit.blur();
    expect((await saved).ok()).toBe(true);

    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await visitor.getByLabel("Your name").fill("Alice Example");
    await visitor.getByRole("button", { name: "Submit" }).click();
    await expect(
      visitor.getByText("Your response has been recorded"),
    ).toBeVisible();

    await visitor.goto(`/f/${form.slug}`);
    await expect(
      visitor.getByText(
        "This form is closed: it received the maximum number of responses.",
      ),
    ).toBeVisible();
    await expect(visitor.getByRole("button", { name: "Submit" })).toHaveCount(
      0,
    );
    await context.close();

    await page.goto(`/forms/${form.id}/responses`);
    await expect(
      page.getByText("Closed · limit reached").first(),
    ).toBeVisible();
  });

  test("a form whose closing date passed shows its closed state", async ({
    page,
    browser,
  }) => {
    await login(page);
    const form = await apiCreatePublishedForm(page);
    await page.goto(`/forms/${form.id}/settings`);

    const closesAt = page.getByLabel("Accept responses until");
    const saved = patchForm(page);
    await closesAt.fill("2020-02-03T10:00");
    await closesAt.blur();
    expect((await saved).ok()).toBe(true);

    const { context, page: visitor } = await newAnonymousPage(browser);
    await visitor.goto(`/f/${form.slug}`);
    await expect(
      visitor.getByText("This form is closed: its deadline has passed."),
    ).toBeVisible();
    await context.close();
    await page.goto("/forms");
    // The badge is rendered twice (phone slot hidden on desktop): pick the visible one.
    await expect(
      page.getByText(/Closed on Feb 3, 2020/).locator("visible=true").first(),
    ).toBeVisible();
  });
});
