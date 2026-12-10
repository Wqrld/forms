import { PublicQuestion } from "../api/types";
import { buildAnswer } from "../utils/answers";
import { parseNumber } from "../utils/number";
import { parsePrefill } from "../utils/prefill";

const q = (type: PublicQuestion["type"], config = {}): PublicQuestion => ({
  id: "a",
  type,
  key: "a",
  title: "a",
  description: "",
  required: false,
  config,
  validation: null,
});

describe("parseNumber", () => {
  it("accepts a dot or a comma as decimal separator", () => {
    expect(parseNumber("3.5")).toBe(3.5);
    expect(parseNumber("3,5", "fr")).toBe(3.5);
    expect(parseNumber("3,5", "nl")).toBe(3.5);
    expect(parseNumber("3,5", "en")).toBe(3.5);
    expect(parseNumber("-0,25", "fr")).toBe(-0.25);
    expect(parseNumber(" 12 ")).toBe(12);
    expect(parseNumber(".5")).toBe(0.5);
  });

  it("reads grouping separators", () => {
    expect(parseNumber("1 234,5", "fr")).toBe(1234.5);
    expect(parseNumber("1 234", "fr")).toBe(1234);
    expect(parseNumber("1.234,5", "nl")).toBe(1234.5);
    expect(parseNumber("1,234.5", "en")).toBe(1234.5);
    expect(parseNumber("1,234", "en")).toBe(1234);
    expect(parseNumber("1,234", "fr")).toBe(1.234);
  });

  it("refuses what is not a number", () => {
    for (const text of [
      "",
      "abc",
      "1e5",
      "1,2,3",
      "--1",
      "1.2.3",
      "Infinity",
    ]) {
      expect(parseNumber(text, "fr")).toBeNull();
    }
  });
});

describe("number, rating and time answers", () => {
  it("stores a number, whatever the separator", () => {
    expect(buildAnswer(q("number"), "3,5", "fr")).toBe(3.5);
    expect(buildAnswer(q("number"), "  ")).toBeUndefined();
    // Not a number: sent as is so that the API reports the error.
    expect(buildAnswer(q("number"), "abc")).toBe("abc");
  });

  it("stores a rating as a number and a time as text", () => {
    expect(buildAnswer(q("rating"), "4")).toBe(4);
    expect(buildAnswer(q("rating"), "")).toBeUndefined();
    expect(buildAnswer(q("time"), "09:30")).toBe("09:30");
  });

  it("pre-fills the three types, ignoring bad values", () => {
    const questions = [
      { ...q("number"), id: "n", key: "n" },
      { ...q("rating", { max: 5 }), id: "r", key: "r" },
      { ...q("time"), id: "t", key: "t" },
    ];
    expect(
      parsePrefill(new URLSearchParams("p.n=2.5&p.r=4&p.t=09:30"), questions),
    ).toEqual({ n: "2.5", r: "4", t: "09:30" });
    expect(
      parsePrefill(new URLSearchParams("p.n=x&p.r=9&p.t=25:00"), questions),
    ).toEqual({});
  });
});
