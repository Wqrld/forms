import { Question } from "@/features/forms/api/types";
import {
  configForTypeChange,
  isSavable,
  moveItem,
  newOptionId,
  normalizeChoiceConfig,
  insertOptions,
  questionNumbers,
  splitPastedOptions,
} from "../utils/questions";

const q = (id: string, type: Question["type"]): Question => ({
  id,
  position: 0,
  type,
  title: "",
  description: "",
  required: false,
  config: {},
  key: null,
  validation: null,
});

describe("newOptionId", () => {
  it("matches the backend pattern and avoids existing ids", () => {
    const first = newOptionId();
    expect(first).toMatch(/^[\w-]{1,32}$/);
    // A constant rng collides with the existing id until it gives another one.
    let calls = 0;
    const rng = () => (calls++ < 8 ? 0 : 0.5);
    const second = newOptionId(["aaaaaaaa"], rng);
    expect(second).not.toBe("aaaaaaaa");
  });
});

describe("configForTypeChange", () => {
  it("gives a default option when switching from a non-choice type", () => {
    const config = configForTypeChange(
      "short_text",
      "single_choice",
      {},
      "Option 1",
    );
    expect(config.options).toHaveLength(1);
    expect((config.options as { label: string }[])[0].label).toBe("Option 1");
  });

  it("keeps options and drops keys the new type rejects", () => {
    const options = [{ id: "a", label: "A" }];
    const config = configForTypeChange("multiple_choice", "dropdown", {
      options,
      allow_other: true,
      min_selected: 1,
    });
    expect(config).toEqual({ options });
  });

  it("gives scale defaults and empties configs of plain types", () => {
    expect(configForTypeChange("short_text", "linear_scale", {})).toEqual({
      min: 1,
      max: 5,
      min_label: "",
      max_label: "",
    });
    expect(configForTypeChange("dropdown", "date", { options: [] })).toEqual(
      {},
    );
  });

  it("does not carry the bounds of another type over to the new ones", () => {
    const scale = { min: 1, max: 7, min_label: "a", max_label: "b" };
    expect(configForTypeChange("linear_scale", "rating", scale)).toEqual({
      max: 5,
    });
    expect(configForTypeChange("linear_scale", "time", scale)).toEqual({});
    expect(configForTypeChange("linear_scale", "number", scale)).toEqual({});
    expect(configForTypeChange("number", "short_text", { min: 1 })).toEqual({});
  });
});

describe("normalizeChoiceConfig", () => {
  it("clamps selection bounds to the number of options", () => {
    const config = normalizeChoiceConfig("multiple_choice", {
      options: [{ id: "a", label: "A" }],
      min_selected: 2,
      max_selected: 3,
    });
    expect(config.min_selected).toBe(1);
    expect(config.max_selected).toBe(1);
  });
});

describe("isSavable / moveItem / questionNumbers", () => {
  it("refuses options with an empty label", () => {
    expect(isSavable({ config: { options: [{ id: "a", label: " " }] } })).toBe(
      false,
    );
    expect(isSavable({ title: "x" })).toBe(true);
  });

  it("moves items", () => {
    expect(moveItem(["a", "b", "c"], 0, 2)).toEqual(["b", "c", "a"]);
    expect(moveItem(["a", "b"], 0, 5)).toEqual(["a", "b"]);
  });

  it("does not number text blocks", () => {
    expect(
      questionNumbers([
        q("a", "short_text"),
        q("b", "text_block"),
        q("c", "date"),
      ]),
    ).toEqual({ a: 1, c: 2 });
  });
});

describe("splitPastedOptions", () => {
  it("returns null for a single line", () => {
    expect(splitPastedOptions("Paris")).toBeNull();
    expect(splitPastedOptions("Paris\n\n")).toBeNull();
  });

  it("splits lines, dropping blanks and list bullets", () => {
    expect(
      splitPastedOptions("- Paris\r\n\n* Lyon\n• Lille\n1. Nice\nb) Metz\n  Brest  "),
    ).toEqual(["Paris", "Lyon", "Lille", "Nice", "Metz", "Brest"]);
  });

  it("keeps words that only look like a letter", () => {
    expect(splitPastedOptions("a bit\nI. Roman")).toEqual(["a bit", "Roman"]);
  });
});

describe("insertOptions", () => {
  it("inserts after the index with fresh unique ids", () => {
    const options = [
      { id: "a", label: "A" },
      { id: "b", label: "B" },
    ];
    const result = insertOptions(options, 0, ["X", "Y"]);
    expect(result.options.map((o) => o.label)).toEqual(["A", "X", "Y", "B"]);
    expect(result.ids).toHaveLength(2);
    expect(new Set(result.options.map((o) => o.id)).size).toBe(4);
    expect(result.options.slice(1, 3).map((o) => o.id)).toEqual(result.ids);
  });
});
