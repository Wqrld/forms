import { capitalizeRegion, findLanguage } from "../utils";

describe("i18n utils", () => {
  it("formats locales for CunninghamProvider", () => {
    expect(capitalizeRegion("fr-fr")).toBe("fr-FR");
    expect(capitalizeRegion("en")).toBe("en");
  });

  it("matches supported languages regardless of the region", () => {
    expect(findLanguage("fr")?.value).toBe("fr-fr");
    expect(findLanguage("en-GB")?.value).toBe("en-us");
    expect(findLanguage("nl_BE")?.value).toBe("nl-nl");
    expect(findLanguage("de-de")).toBeUndefined();
    expect(findLanguage(null)).toBeUndefined();
  });
});
