import { parseViewMode } from "../utils/view";

describe("parseViewMode", () => {
  it("reads grid and defaults to list", () => {
    expect(parseViewMode("grid")).toBe("grid");
    expect(parseViewMode("list")).toBe("list");
    expect(parseViewMode(null)).toBe("list");
    expect(parseViewMode("<script>")).toBe("list");
  });
});
