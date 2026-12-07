import { isEmbedMode } from "../utils/embed";

describe("isEmbedMode", () => {
  it("is on for embed=1 or true", () => {
    expect(isEmbedMode("1")).toBe(true);
    expect(isEmbedMode("true")).toBe(true);
    expect(isEmbedMode(["1", "0"])).toBe(true);
  });

  it("is off otherwise", () => {
    expect(isEmbedMode(undefined)).toBe(false);
    expect(isEmbedMode("0")).toBe(false);
    expect(isEmbedMode("")).toBe(false);
    expect(isEmbedMode([])).toBe(false);
  });
});
