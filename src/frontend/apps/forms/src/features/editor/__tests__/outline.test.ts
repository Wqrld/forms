import { Question } from "@/features/forms/api/types";
import { buildOutline, outlineLabel, pickActiveId } from "../utils/outline";
import { questionNumbers } from "../utils/questions";

const q = (id: string, type: Question["type"], title = ""): Question => ({
  id,
  position: 0,
  type,
  title,
  description: "",
  required: false,
  config: {},
  key: null,
  validation: null,
});

const fallbacks = {
  untitled: "Untitled question",
  typeLabel: "Title and description",
};

describe("outlineLabel", () => {
  it("uses the first non-empty line of the title", () => {
    expect(
      outlineLabel(q("a", "short_text", "\n  Your name \nmore"), fallbacks),
    ).toEqual({
      label: "Your name",
      placeholder: false,
    });
  });

  it("falls back to the untitled text, or to the type label for text blocks", () => {
    expect(outlineLabel(q("a", "short_text", "  "), fallbacks)).toEqual({
      label: "Untitled question",
      placeholder: true,
    });
    expect(outlineLabel(q("b", "text_block"), fallbacks).label).toBe(
      "Title and description",
    );
  });
});

describe("buildOutline", () => {
  it("numbers answerable questions only", () => {
    const questions = [
      q("a", "short_text", "A"),
      q("b", "text_block", "Intro"),
      q("c", "date"),
    ];
    const items = buildOutline(questions, questionNumbers(questions), {
      untitled: "Untitled question",
      typeLabel: () => "Title and description",
    });
    expect(items.map((i) => [i.kind, i.number, i.label])).toEqual([
      ["question", 1, "A"],
      ["text_block", undefined, "Intro"],
      ["question", 2, "Untitled question"],
    ]);
  });
});

describe("pickActiveId", () => {
  const order = ["a", "b", "c"];

  it("prefers the selected block while it is in view", () => {
    expect(pickActiveId(order, new Set(["a", "b"]), "b", null)).toBe("b");
  });

  it("otherwise takes the first block of the document in view", () => {
    expect(pickActiveId(order, new Set(["c", "b"]), "a", null)).toBe("b");
  });

  it("keeps the previous item while nothing is in view, unless it was removed", () => {
    expect(pickActiveId(order, new Set(), null, "b")).toBe("b");
    expect(pickActiveId(order, new Set(), null, "gone")).toBeNull();
  });
});
