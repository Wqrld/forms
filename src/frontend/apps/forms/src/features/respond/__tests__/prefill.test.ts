import { PublicQuestion } from "../api/types";
import {
  buildPrefillUrl,
  isValidKey,
  parseHidden,
  parsePrefill,
} from "../utils/prefill";

const q = (
  id: string,
  type: PublicQuestion["type"],
  key: string | null,
  config: Record<string, unknown> = {},
): PublicQuestion => ({
  id,
  type,
  key,
  title: id,
  description: "",
  required: false,
  config,
  validation: null,
});

const options = [
  { id: "o1", label: "Red" },
  { id: "o2", label: "Green, dark" },
  { id: "o3", label: "Blue" },
];

const questions = [
  q("q1", "short_text", "name"),
  q("q2", "single_choice", "colour", { options }),
  q("q3", "multiple_choice", "tags", { options }),
  q("q4", "linear_scale", "score", { min: 1, max: 5 }),
  q("q5", "date", "day"),
  q("q6", "email", "mail"),
  q("q7", "dropdown", "pick", { options }),
  q("q8", "long_text", "bio", { max_length: 10 }),
  q("q9", "short_text", null),
  q("q10", "text_block", null),
];

const params = (search: string) => new URLSearchParams(search);

describe("isValidKey", () => {
  it("follows the backend pattern", () => {
    expect(isValidKey("source")).toBe(true);
    expect(isValidKey("a-b_c9")).toBe(true);
    expect(isValidKey("9a")).toBe(true);
    expect(isValidKey("")).toBe(false);
    expect(isValidKey("-a")).toBe(false);
    expect(isValidKey("A")).toBe(false);
    expect(isValidKey("a b")).toBe(false);
    expect(isValidKey("a".repeat(65))).toBe(false);
    expect(isValidKey("a".repeat(64))).toBe(true);
  });
});

describe("parsePrefill", () => {
  it("sets text answers", () => {
    expect(parsePrefill(params("p.name=Ada%20Lovelace"), questions)).toEqual({
      q1: "Ada Lovelace",
    });
  });

  it("matches a single choice by label (case-insensitive) or id", () => {
    expect(parsePrefill(params("p.colour=red"), questions).q2).toEqual({
      choice: "o1",
      other: "",
    });
    expect(parsePrefill(params("p.colour=o3"), questions).q2).toEqual({
      choice: "o3",
      other: "",
    });
    expect(parsePrefill(params("p.colour=pink"), questions)).toEqual({});
  });

  it("matches dropdowns by label or id", () => {
    expect(parsePrefill(params("p.pick=GREEN, dark"), questions).q7).toBe("o2");
    expect(parsePrefill(params("p.pick=o1"), questions).q7).toBe("o1");
  });

  it("matches multiple choices from comma-separated labels or ids", () => {
    expect(parsePrefill(params("p.tags=red,o3"), questions).q3).toEqual({
      options: ["o1", "o3"],
      otherOn: false,
      other: "",
    });
    expect(parsePrefill(params("p.tags=red,nope"), questions)).toEqual({});
  });

  it("accepts a label that contains a comma", () => {
    expect(
      parsePrefill(params("p.tags=Green%2C%20dark"), questions).q3,
    ).toEqual({ options: ["o2"], otherOn: false, other: "" });
  });

  it("accepts scale numbers in range only", () => {
    expect(parsePrefill(params("p.score=4"), questions).q4).toBe("4");
    expect(parsePrefill(params("p.score=6"), questions)).toEqual({});
    expect(parsePrefill(params("p.score=0"), questions)).toEqual({});
    expect(parsePrefill(params("p.score=2.5"), questions)).toEqual({});
    expect(parsePrefill(params("p.score=abc"), questions)).toEqual({});
  });

  it("accepts ISO dates only", () => {
    expect(parsePrefill(params("p.day=2026-02-28"), questions).q5).toBe(
      "2026-02-28",
    );
    expect(parsePrefill(params("p.day=2026-02-30"), questions)).toEqual({});
    expect(parsePrefill(params("p.day=28/02/2026"), questions)).toEqual({});
  });

  it("validates emails and max length", () => {
    expect(parsePrefill(params("p.mail=a@example.org"), questions).q6).toBe(
      "a@example.org",
    );
    expect(parsePrefill(params("p.mail=nope"), questions)).toEqual({});
    expect(parsePrefill(params("p.bio=" + "x".repeat(11)), questions)).toEqual(
      {},
    );
  });

  it("ignores unknown keys, keyless questions and other prefixes", () => {
    expect(
      parsePrefill(params("p.unknown=1&name=x&h.name=y&p.=z"), questions),
    ).toEqual({});
  });
});

describe("parseHidden", () => {
  it("reads declared hidden fields only", () => {
    expect(
      parseHidden(params("h.source=newsletter&h.other=x&source=y"), ["source"]),
    ).toEqual({ source: "newsletter" });
  });

  it("ignores empty and too long values, and old versions without hidden fields", () => {
    expect(parseHidden(params("h.a="), ["a"])).toEqual({});
    expect(parseHidden(params("h.a=" + "x".repeat(501)), ["a"])).toEqual({});
    expect(parseHidden(params("h.a=1"), undefined)).toEqual({});
  });
});

describe("buildPrefillUrl", () => {
  const base = "https://forms.example.org/f/abc";

  it("returns the base when nothing is filled in", () => {
    expect(buildPrefillUrl(base, questions, {})).toBe(base);
  });

  it("encodes the values", () => {
    expect(buildPrefillUrl(base, questions, { q1: "Ada & Bob" })).toBe(
      `${base}?p.name=Ada%20%26%20Bob`,
    );
  });

  it("skips keyless questions and blanks", () => {
    expect(buildPrefillUrl(base, questions, { q9: "x", q1: "  " })).toBe(base);
  });

  it("round-trips through the parser", () => {
    const drafts = {
      q1: "Ada",
      q2: { choice: "o3", other: "" },
      q3: { options: ["o1", "o2"], otherOn: false, other: "" },
      q4: "3",
      q5: "2026-01-31",
      q6: "ada@example.org",
      q7: "o2",
    };
    const url = buildPrefillUrl(base, questions, drafts);
    const parsed = parsePrefill(new URL(url).searchParams, questions);
    expect(parsed).toEqual(drafts);
  });

  it("ignores the Other choice of a single choice", () => {
    expect(
      buildPrefillUrl(base, questions, {
        q2: { choice: "__other", other: "x" },
      }),
    ).toBe(base);
  });
});
