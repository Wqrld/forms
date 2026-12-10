import {
  countCollaborators,
  findSelected,
  parseInfoOpen,
  parseViewMode,
} from "../utils/view";

describe("parseViewMode", () => {
  it("reads grid and defaults to list", () => {
    expect(parseViewMode("grid")).toBe("grid");
    expect(parseViewMode("list")).toBe("list");
    expect(parseViewMode(null)).toBe("list");
    expect(parseViewMode("<script>")).toBe("list");
  });
});

describe("parseInfoOpen", () => {
  it("is open only for the stored flag", () => {
    expect(parseInfoOpen("1")).toBe(true);
    expect(parseInfoOpen("0")).toBe(false);
    expect(parseInfoOpen(null)).toBe(false);
  });
});

describe("findSelected", () => {
  const items = [{ id: "a" }, { id: "b" }];
  it("finds the selected item", () => {
    expect(findSelected(items, "b")).toBe(items[1]);
  });
  it("is null without selection or once the item left the list", () => {
    expect(findSelected(items, null)).toBeNull();
    expect(findSelected(items, "gone")).toBeNull();
  });
});

describe("countCollaborators", () => {
  it("ignores the owner", () => {
    expect(
      countCollaborators([
        { role: "owner" },
        { role: "editor" },
        { role: "reader" },
      ]),
    ).toBe(2);
    expect(countCollaborators(undefined)).toBe(0);
  });
});
