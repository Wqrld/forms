import { DEFAULT_THEME, resolveTheme } from "../theme";

describe("resolveTheme", () => {
  it("falls back to the La Suite default theme when FRONTEND_THEME is unset", () => {
    expect(DEFAULT_THEME).toBe("default");
    expect(resolveTheme(undefined)).toBe("default");
    expect(resolveTheme(null)).toBe("default");
    expect(resolveTheme("")).toBe("default");
  });

  it("applies a theme shipped by the design system", () => {
    expect(resolveTheme("dark")).toBe("dark");
    expect(resolveTheme("dsfr-light")).toBe("dsfr-light");
  });

  it("ignores an unknown theme", () => {
    expect(resolveTheme("google-forms")).toBe("default");
    expect(resolveTheme("toString")).toBe("default");
  });
});
