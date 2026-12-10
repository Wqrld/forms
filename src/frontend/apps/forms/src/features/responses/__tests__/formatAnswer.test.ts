import {
  formatAnswer,
  formatAnswerText,
  plainText,
} from "../utils/formatAnswer";

const choice = (type: "single_choice" | "multiple_choice" | "dropdown") => ({
  type,
  config: {
    options: [
      { id: "o1", label: "Paris" },
      { id: "o2", label: "Lyon" },
    ],
  },
});

describe("formatAnswer", () => {
  it("returns text, email, date and scale values as strings", () => {
    expect(formatAnswerText({ type: "short_text", config: {} }, "hi")).toBe(
      "hi",
    );
    expect(formatAnswerText({ type: "date", config: {} }, "2026-01-02")).toBe(
      "2026-01-02",
    );
    expect(formatAnswerText({ type: "linear_scale", config: {} }, 4)).toBe("4");
    expect(formatAnswerText({ type: "linear_scale", config: {} }, 0)).toBe("0");
  });

  it("gives nothing for empty answers", () => {
    expect(formatAnswer({ type: "short_text", config: {} }, "")).toEqual([]);
    expect(formatAnswer({ type: "short_text", config: {} }, null)).toEqual([]);
    expect(formatAnswer({ type: "short_text", config: {} }, undefined)).toEqual(
      [],
    );
  });

  it("maps a single option id to its label", () => {
    expect(formatAnswer(choice("single_choice"), { option: "o2" })).toEqual([
      { text: "Lyon" },
    ]);
    expect(formatAnswerText(choice("dropdown"), { option: "o1" })).toBe(
      "Paris",
    );
  });

  it("keeps unknown option ids raw and muted", () => {
    expect(formatAnswer(choice("single_choice"), { option: "gone" })).toEqual([
      { text: "gone", muted: true },
    ]);
  });

  it("formats the Other answer", () => {
    expect(formatAnswerText(choice("single_choice"), { other: "Nice" })).toBe(
      "Other: Nice",
    );
    expect(
      formatAnswerText(
        choice("single_choice"),
        { other: "Nice" },
        { other: "Autre" },
      ),
    ).toBe("Autre: Nice");
  });

  it("formats multiple choices with options and other", () => {
    expect(
      formatAnswer(choice("multiple_choice"), {
        options: ["o1", "x"],
        other: "Nice",
      }),
    ).toEqual([
      { text: "Paris" },
      { text: "x", muted: true },
      { text: "Other: Nice" },
    ]);
    expect(formatAnswer(choice("multiple_choice"), { options: [] })).toEqual(
      [],
    );
  });

  it("does not crash on malformed values", () => {
    expect(formatAnswer(choice("single_choice"), "o1")).toEqual([
      { text: "o1", muted: true },
    ]);
  });
});

describe("answers that do not fit the question type", () => {
  it("never prints [object Object]", () => {
    const text = formatAnswerText(
      { type: "short_text", config: {} },
      { option: "o1" },
    );
    expect(text).toBe("option: o1");
    expect(plainText({ options: ["a", "b"], other: "x" })).toBe(
      "options: a, b, other: x",
    );
    expect(
      formatAnswer({ type: "short_text", config: {} }, { option: "o1" })[0]
        .muted,
    ).toBe(true);
  });
});

describe("formatAnswer of number, rating and time", () => {
  it("formats numbers in the locale and ratings out of their maximum", () => {
    const number = { type: "number" as const, config: {} };
    expect(formatAnswerText(number, 3.5)).toBe("3.5");
    expect(formatAnswerText(number, 3.5, { other: "", locale: "fr" })).toBe(
      "3,5",
    );
    expect(formatAnswerText(number, 1234, { other: "", locale: "en" })).toBe(
      "1234",
    );
    expect(formatAnswerText(number, 0)).toBe("0");
    expect(formatAnswerText({ type: "rating", config: { max: 10 } }, 7)).toBe(
      "7/10",
    );
    expect(formatAnswerText({ type: "rating", config: {} }, 4)).toBe("4/5");
    expect(formatAnswerText({ type: "time", config: {} }, "09:30")).toBe(
      "09:30",
    );
  });
});
