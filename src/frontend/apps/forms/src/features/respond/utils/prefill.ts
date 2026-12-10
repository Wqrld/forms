import { getOptions } from "@/features/editor/utils/questions";
import { PublicQuestion } from "../api/types";
import { OTHER, Draft, Drafts, buildAnswer } from "./answers";
import { parseNumber } from "./number";

/** Same pattern as the backend: question keys and hidden field names. */
export const KEY_PATTERN = /^[a-z0-9][a-z0-9_-]*$/;
export const KEY_MAX_LENGTH = 64;
export const HIDDEN_FIELDS_MAX = 20;
/** Longest hidden value the backend accepts. */
export const HIDDEN_VALUE_MAX_LENGTH = 500;

export const PREFILL_PREFIX = "p.";
export const HIDDEN_PREFIX = "h.";

export const isValidKey = (key: string): boolean =>
  key.length <= KEY_MAX_LENGTH && KEY_PATTERN.test(key);

const EMAIL_RE = /^[^\s@]+@[^\s@]+$/;
const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

const isIsoDate = (value: string): boolean => {
  const match = ISO_DATE_RE.exec(value);
  if (!match) {
    return false;
  }
  const [year, month, day] = match.slice(1).map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return (
    date.getUTCFullYear() === year &&
    date.getUTCMonth() === month - 1 &&
    date.getUTCDate() === day
  );
};

/** Option of a question matching `value` by id, else by label (case-insensitive). */
const findOption = (question: PublicQuestion, value: string) => {
  const options = getOptions(question.config);
  const wanted = value.trim();
  return (
    options.find((option) => option.id === wanted) ??
    options.find(
      (option) => option.label.trim().toLowerCase() === wanted.toLowerCase(),
    )
  );
};

/** Initial draft of a question from the text of its `p.<key>` parameter, or `undefined`. */
export const prefillDraft = (
  question: PublicQuestion,
  raw: string,
): Draft | undefined => {
  switch (question.type) {
    case "short_text":
    case "long_text": {
      const max = question.config.max_length;
      if (typeof max === "number" && raw.length > max) {
        return undefined;
      }
      return raw;
    }
    case "email":
      return EMAIL_RE.test(raw.trim()) ? raw.trim() : undefined;
    case "single_choice": {
      const option = findOption(question, raw);
      return option ? { choice: option.id, other: "" } : undefined;
    }
    case "dropdown":
      return findOption(question, raw)?.id;
    case "multiple_choice": {
      const ids: string[] = [];
      for (const part of raw.split(",")) {
        const option = part.trim() ? findOption(question, part) : undefined;
        if (!option) {
          // A label may itself contain commas: fall back to the whole text as one option.
          const whole = findOption(question, raw);
          return whole
            ? { options: [whole.id], otherOn: false, other: "" }
            : undefined;
        }
        if (!ids.includes(option.id)) {
          ids.push(option.id);
        }
      }
      return ids.length
        ? { options: ids, otherOn: false, other: "" }
        : undefined;
    }
    case "linear_scale": {
      const value = raw.trim();
      const min =
        typeof question.config.min === "number" ? question.config.min : 1;
      const max =
        typeof question.config.max === "number" ? question.config.max : 5;
      const n = Number(value);
      return value !== "" && Number.isInteger(n) && n >= min && n <= max
        ? String(n)
        : undefined;
    }
    case "rating": {
      const max =
        typeof question.config.max === "number" ? question.config.max : 5;
      const n = Number(raw.trim());
      return raw.trim() !== "" && Number.isInteger(n) && n >= 1 && n <= max
        ? String(n)
        : undefined;
    }
    case "number": {
      const n = parseNumber(raw.trim(), "en");
      return n === null ? undefined : String(n);
    }
    case "time":
      return /^([01]\d|2[0-3]):[0-5]\d$/.test(raw.trim())
        ? raw.trim()
        : undefined;
    case "date":
      return isIsoDate(raw.trim()) ? raw.trim() : undefined;
    default:
      return undefined;
  }
};

/** Initial answers from the `p.<key>=value` parameters. Unknown keys and bad values are ignored. */
export const parsePrefill = (
  params: URLSearchParams,
  questions: PublicQuestion[],
): Drafts => {
  const drafts: Drafts = {};
  for (const question of questions) {
    if (!question.key) {
      continue;
    }
    const raw = params.get(`${PREFILL_PREFIX}${question.key}`);
    if (raw === null) {
      continue;
    }
    const draft = prefillDraft(question, raw);
    if (draft !== undefined) {
      drafts[question.id] = draft;
    }
  }
  return drafts;
};

/** Values of the `h.<key>=value` parameters, for the declared hidden fields only. */
export const parseHidden = (
  params: URLSearchParams,
  hiddenFields: string[] | undefined,
): Record<string, string> => {
  const hidden: Record<string, string> = {};
  for (const key of hiddenFields ?? []) {
    const value = params.get(`${HIDDEN_PREFIX}${key}`);
    if (
      value !== null &&
      value !== "" &&
      value.length <= HIDDEN_VALUE_MAX_LENGTH
    ) {
      hidden[key] = value;
    }
  }
  return hidden;
};

/** URL text of the answer of a question (inverse of `prefillDraft`), or `undefined`. */
const draftToParam = (
  question: PublicQuestion,
  draft: Draft | undefined,
): string | undefined => {
  const answer = buildAnswer(question, draft);
  if (answer === undefined) {
    return undefined;
  }
  const options = getOptions(question.config);
  const label = (id: string) => options.find((o) => o.id === id)?.label;
  if (question.type === "single_choice" || question.type === "dropdown") {
    const choice = (answer as { option?: string }).option;
    if (!choice || choice === OTHER) {
      return undefined;
    }
    return label(choice);
  }
  if (question.type === "multiple_choice") {
    const ids = (answer as { options: string[] }).options;
    const labels = ids.map(label).filter((l): l is string => !!l);
    if (labels.length === 0) {
      return undefined;
    }
    // Labels with commas would split: use the ids then.
    return labels.some((l) => l.includes(","))
      ? ids.join(",")
      : labels.join(",");
  }
  return String(answer);
};

/**
 * Pre-filled respond URL: `base` plus `p.<key>=value` for each keyed, answered question.
 * `base` is returned as is when nothing is filled in.
 */
export const buildPrefillUrl = (
  base: string,
  questions: PublicQuestion[],
  drafts: Drafts,
): string => {
  const pairs: string[] = [];
  for (const question of questions) {
    if (!question.key) {
      continue;
    }
    const value = draftToParam(question, drafts[question.id]);
    if (value !== undefined) {
      pairs.push(
        `${PREFILL_PREFIX}${question.key}=${encodeURIComponent(value)}`,
      );
    }
  }
  return pairs.length ? `${base}?${pairs.join("&")}` : base;
};
