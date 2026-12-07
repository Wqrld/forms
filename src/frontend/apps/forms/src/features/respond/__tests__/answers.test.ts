import { PublicQuestion } from "../api/types";
import {
  buildAnswers,
  keepCompatibleDrafts,
  OTHER,
  firstErrorCode,
  parseAnswerErrors,
  validateRequired,
} from "../utils/answers";

const q = (
  id: string,
  type: PublicQuestion["type"],
  required = false,
): PublicQuestion => ({
  id,
  type,
  title: id,
  description: "",
  required,
  config: {},
  validation: null,
});

describe("buildAnswers", () => {
  it("formats the answers by question type and skips the empty ones", () => {
    const questions = [
      q("a", "short_text"),
      q("b", "single_choice"),
      q("c", "multiple_choice"),
      q("d", "linear_scale"),
      q("e", "dropdown"),
      q("f", "date"),
      q("g", "text_block"),
      q("h", "long_text"),
    ];
    expect(
      buildAnswers(questions, {
        a: "  hello ",
        b: { choice: "x", other: "" },
        c: { options: ["1", "2"], otherOn: true, other: " more " },
        d: "3",
        e: "opt",
        f: "2026-01-31",
        h: "   ",
      }),
    ).toEqual({
      a: "hello",
      b: { option: "x" },
      c: { options: ["1", "2"], other: "more" },
      d: 3,
      e: { option: "opt" },
      f: "2026-01-31",
    });
  });

  it("handles the Other text and empty selections", () => {
    const questions = [q("b", "single_choice"), q("c", "multiple_choice")];
    expect(
      buildAnswers(questions, {
        b: { choice: OTHER, other: " mine " },
        c: { options: [], otherOn: false, other: "ignored" },
      }),
    ).toEqual({ b: { other: "mine" } });
    expect(
      buildAnswers(questions, { b: { choice: OTHER, other: " " } }),
    ).toEqual({});
  });

  it("keeps a scale answer of 0", () => {
    expect(buildAnswers([q("d", "linear_scale")], { d: "0" })).toEqual({
      d: 0,
    });
  });
});

describe("validateRequired", () => {
  it("flags the unanswered required questions only", () => {
    const questions = [
      q("a", "short_text", true),
      q("b", "short_text"),
      q("c", "multiple_choice", true),
      q("d", "text_block", true),
      q("e", "single_choice", true),
    ];
    expect(
      validateRequired(questions, {
        a: " ",
        c: { options: ["1"], otherOn: false, other: "" },
        e: { choice: OTHER, other: "" },
      }),
    ).toEqual({ a: "required", e: "required" });
  });
});

describe("parseAnswerErrors", () => {
  it("reads the first code of each question and the email", () => {
    expect(
      parseAnswerErrors({
        type: "validation_error",
        errors: [
          { attr: "answers.a", code: "too_long", detail: "" },
          { attr: "answers.a", code: "x", detail: "" },
          { attr: "answers.b", code: "required", detail: "" },
          { attr: "respondent_email", code: "invalid", detail: "" },
          { attr: "version", code: "invalid", detail: "" },
        ],
      }),
    ).toEqual({ a: "too_long", b: "required", respondent_email: "invalid" });
  });

  it("ignores other bodies", () => {
    expect(parseAnswerErrors({ detail: "nope" })).toEqual({});
    expect(parseAnswerErrors(undefined)).toEqual({});
  });
});

describe("firstErrorCode", () => {
  it("reads the code of the first error", () => {
    expect(
      firstErrorCode({
        type: "client_error",
        errors: [{ code: "version_outdated" }],
      }),
    ).toBe("version_outdated");
    expect(firstErrorCode(null)).toBeUndefined();
  });
});

describe("keepCompatibleDrafts", () => {
  it("drops the drafts of removed or retyped questions", () => {
    const before = [q("a", "short_text"), q("b", "short_text"), q("c", "date")];
    const after = [q("a", "short_text"), q("b", "dropdown")];
    expect(
      keepCompatibleDrafts(before, after, { a: "x", b: "y", c: "z" }),
    ).toEqual({ a: "x" });
  });
});
