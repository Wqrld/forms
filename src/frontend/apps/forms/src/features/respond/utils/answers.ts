import { AnswerValue, PublicQuestion } from "../api/types";
import { parseNumber } from "./number";

/** Value of the "Other" radio of a single choice. */
export const OTHER = "__other";

export type ChoiceDraft = { choice: string; other: string };
export type MultiDraft = { options: string[]; otherOn: boolean; other: string };
/** What the respondent typed or picked: a string for text, date, scale and dropdown questions. */
export type Draft = string | ChoiceDraft | MultiDraft;
export type Drafts = Record<string, Draft>;

/** Question types the respondent can answer. */
export const isAnswerable = (question: PublicQuestion) =>
  question.type !== "text_block";

export const emptyDraft = (question: PublicQuestion): Draft => {
  switch (question.type) {
    case "single_choice":
      return { choice: "", other: "" };
    case "multiple_choice":
      return { options: [], otherOn: false, other: "" };
    default:
      return "";
  }
};

/** API value of a draft, or `undefined` if the question is not answered. */
export const buildAnswer = (
  question: PublicQuestion,
  draft: Draft | undefined,
  locale?: string,
): AnswerValue | undefined => {
  if (draft === undefined) {
    return undefined;
  }
  switch (question.type) {
    case "text_block":
      return undefined;
    case "single_choice": {
      const { choice, other } = draft as ChoiceDraft;
      if (choice === OTHER) {
        return other.trim() ? { other: other.trim() } : undefined;
      }
      return choice ? { option: choice } : undefined;
    }
    case "dropdown":
      return draft ? { option: draft as string } : undefined;
    case "multiple_choice": {
      const { options, otherOn, other } = draft as MultiDraft;
      const text = otherOn ? other.trim() : "";
      if (options.length === 0 && !text) {
        return undefined;
      }
      return text ? { options, other: text } : { options };
    }
    case "linear_scale":
    case "rating": {
      const value = (draft as string).trim();
      return value === "" ? undefined : Number(value);
    }
    case "number": {
      const value = (draft as string).trim();
      // Text that is not a number is sent as is: the API refuses it (`invalid_type`).
      return value === "" ? undefined : (parseNumber(value, locale) ?? value);
    }
    default: {
      const value = (draft as string).trim();
      return value === "" ? undefined : value;
    }
  }
};

/** Answers of the submission: only the answered questions, keyed by question id. */
export const buildAnswers = (
  questions: PublicQuestion[],
  drafts: Drafts,
  locale?: string,
): Record<string, AnswerValue> => {
  const answers: Record<string, AnswerValue> = {};
  for (const question of questions) {
    const answer = buildAnswer(question, drafts[question.id], locale);
    if (answer !== undefined) {
      answers[question.id] = answer;
    }
  }
  return answers;
};

/** Ids of the required questions left unanswered, mapped to the `required` error code. */
export const validateRequired = (
  questions: PublicQuestion[],
  drafts: Drafts,
): Record<string, string> => {
  const errors: Record<string, string> = {};
  for (const question of questions) {
    if (
      isAnswerable(question) &&
      question.required &&
      buildAnswer(question, drafts[question.id]) === undefined
    ) {
      errors[question.id] = "required";
    }
  }
  return errors;
};

/**
 * Per-question error codes of a 400 `{answers: {id: [code]}}` body (first code of each),
 * empty if the body does not have that shape.
 */
type StandardizedError = { code?: unknown; attr?: unknown };

/** The errors of a drf-standardized-errors body: `{errors: [{code, detail, attr}]}`. */
const standardizedErrors = (data: unknown): StandardizedError[] => {
  const errors = (data as { errors?: unknown } | null)?.errors;
  return Array.isArray(errors) ? (errors as StandardizedError[]) : [];
};

/** The code of the first error of an API error body, e.g. `version_outdated`. */
export const firstErrorCode = (data: unknown): string | undefined => {
  const code = standardizedErrors(data)[0]?.code;
  return typeof code === "string" ? code : undefined;
};

/**
 * Per-question error codes of a 400 body, whose errors have `attr: "answers.<question id>"`.
 * `respondent_email` errors are returned under that key. Keeps the first code of each field.
 */
export const parseAnswerErrors = (data: unknown): Record<string, string> => {
  const errors: Record<string, string> = {};
  for (const { attr, code } of standardizedErrors(data)) {
    if (typeof attr !== "string") continue;
    const key = attr.startsWith("answers.")
      ? attr.slice("answers.".length)
      : attr === "respondent_email"
        ? attr
        : undefined;
    if (key && !(key in errors)) {
      errors[key] = typeof code === "string" ? code : "invalid";
    }
  }
  return errors;
};

/** Drafts that still make sense for a new version of the form (same id and type). */
export const keepCompatibleDrafts = (
  previous: PublicQuestion[],
  next: PublicQuestion[],
  drafts: Drafts,
): Drafts => {
  const kept: Drafts = {};
  for (const question of next) {
    const old = previous.find((q) => q.id === question.id);
    if (old && old.type === question.type && question.id in drafts) {
      kept[question.id] = drafts[question.id];
    }
  }
  return kept;
};
