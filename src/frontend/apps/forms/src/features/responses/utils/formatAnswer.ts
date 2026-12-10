import { AnswerValue, Question } from "@/features/forms/api/types";

/** A piece of a formatted answer. `muted` marks values that could not be resolved. */
export type AnswerPart = { text: string; muted?: boolean };

export type AnswerLabels = {
  /** Prefix of the free-text "Other" option, e.g. "Other". */
  other: string;
  /** Locale used to format numbers (e.g. "fr": 3,5); plain digits when absent. */
  locale?: string;
};

const DEFAULT_LABELS: AnswerLabels = { other: "Other" };

type Option = { id: string; label: string };

const optionsOf = (question: Pick<Question, "config">): Option[] => {
  const options = question.config?.options;
  return Array.isArray(options) ? (options as Option[]) : [];
};

/** A number in the given locale, without grouping (the answer is data, not a total). */
export const formatNumber = (value: number, locale?: string): string => {
  try {
    return new Intl.NumberFormat(locale, {
      useGrouping: false,
      maximumFractionDigits: 10,
    }).format(value);
  } catch {
    return String(value);
  }
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const optionPart = (options: Option[], id: unknown): AnswerPart => {
  const found = options.find((option) => option.id === id);
  return found ? { text: found.label } : { text: String(id), muted: true };
};

/** Readable text of any stored value: never "[object Object]". */
export const plainText = (value: unknown): string => {
  if (Array.isArray(value)) {
    return value.map(plainText).join(", ");
  }
  if (isRecord(value)) {
    return Object.entries(value)
      .map(([key, item]) => `${key}: ${plainText(item)}`)
      .join(", ");
  }
  return String(value);
};

/**
 * Turn a stored answer into displayable parts, one per picked option for the choice types
 * (option ids become labels, unknown ids are kept raw and flagged `muted`).
 * Empty answers give no parts.
 */
export const formatAnswer = (
  question: Pick<Question, "type" | "config">,
  value: AnswerValue,
  labels: AnswerLabels = DEFAULT_LABELS,
): AnswerPart[] => {
  if (value === null || value === undefined || value === "") {
    return [];
  }
  switch (question.type) {
    case "single_choice":
    case "dropdown": {
      if (!isRecord(value)) {
        return [{ text: plainText(value), muted: true }];
      }
      if (typeof value.other === "string" && value.other) {
        return [{ text: `${labels.other}: ${value.other}` }];
      }
      return value.option === undefined
        ? []
        : [optionPart(optionsOf(question), value.option)];
    }
    case "multiple_choice": {
      if (!isRecord(value)) {
        return [{ text: plainText(value), muted: true }];
      }
      const ids = Array.isArray(value.options) ? value.options : [];
      const parts = ids.map((id) => optionPart(optionsOf(question), id));
      if (typeof value.other === "string" && value.other) {
        parts.push({ text: `${labels.other}: ${value.other}` });
      }
      return parts;
    }
    case "number": {
      if (typeof value !== "number") {
        return [{ text: plainText(value), muted: true }];
      }
      return [{ text: formatNumber(value, labels.locale) }];
    }
    case "rating": {
      const max =
        typeof question.config?.max === "number" ? question.config.max : 5;
      return [{ text: `${plainText(value)}/${max}` }];
    }
    default:
      return [
        {
          text: plainText(value),
          muted: isRecord(value) || Array.isArray(value),
        },
      ];
  }
};

/** Single-string version of `formatAnswer`, parts joined by a comma. */
export const formatAnswerText = (
  question: Pick<Question, "type" | "config">,
  value: AnswerValue,
  labels?: AnswerLabels,
): string =>
  formatAnswer(question, value, labels)
    .map((part) => part.text)
    .join(", ");
