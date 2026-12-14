import {
  Question,
  QuestionConfig,
  QuestionType,
} from "@/features/forms/api/types";

export type ChoiceOption = { id: string; label: string };

export const QUESTION_TYPES: { type: QuestionType; icon: string }[] = [
  { type: "short_text", icon: "short_text" },
  { type: "long_text", icon: "notes" },
  { type: "email", icon: "mail_outline" },
  { type: "number", icon: "pin" },
  { type: "single_choice", icon: "radio_button_checked" },
  { type: "multiple_choice", icon: "check_box" },
  { type: "dropdown", icon: "arrow_drop_down_circle" },
  { type: "linear_scale", icon: "linear_scale" },
  { type: "rating", icon: "star" },
  { type: "date", icon: "event" },
  { type: "time", icon: "schedule" },
  { type: "text_block", icon: "title" },
];

export const CHOICE_TYPES: QuestionType[] = [
  "single_choice",
  "multiple_choice",
  "dropdown",
];

export const isChoiceType = (type: QuestionType) => CHOICE_TYPES.includes(type);

const ID_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789";

/** Short random option id, `[\w-]+`, at most 32 chars (backend `Option.id`), unique in `existing`. */
export const newOptionId = (
  existing: string[] = [],
  random: () => number = Math.random,
): string => {
  for (;;) {
    let id = "";
    for (let i = 0; i < 8; i += 1) {
      id += ID_CHARS[Math.floor(random() * ID_CHARS.length)];
    }
    if (!existing.includes(id)) {
      return id;
    }
  }
};

/**
 * Lines of a paste into an option, or null when it is a single line (a plain paste). Blank
 * lines and list bullets ("- ", "* ", "• ", "1. ", "a) ") are dropped.
 */
export const splitPastedOptions = (text: string): string[] | null => {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*(?:[-*•]|\d+[.)]|[a-z][.)])\s+/i, "").trim())
    .filter((line) => line !== "");
  return lines.length > 1 ? lines : null;
};

/** `labels` as new options after `index` (with fresh ids), and the ids they got. */
export const insertOptions = (
  options: ChoiceOption[],
  index: number,
  labels: string[],
): { options: ChoiceOption[]; ids: string[] } => {
  const taken = options.map((o) => o.id);
  const added = labels.map((label) => {
    const id = newOptionId(taken);
    taken.push(id);
    return { id, label };
  });
  return {
    options: [
      ...options.slice(0, index + 1),
      ...added,
      ...options.slice(index + 1),
    ],
    ids: added.map((o) => o.id),
  };
};

export const getOptions = (config: QuestionConfig): ChoiceOption[] =>
  Array.isArray(config.options) ? (config.options as ChoiceOption[]) : [];

/** Config keys accepted per type (the backend config models forbid unknown keys). */
const CONFIG_KEYS: Record<QuestionType, string[]> = {
  short_text: [],
  long_text: ["max_length"],
  email: [],
  single_choice: ["options", "allow_other"],
  multiple_choice: ["options", "allow_other", "min_selected", "max_selected"],
  dropdown: ["options"],
  linear_scale: ["min", "max", "min_label", "max_label"],
  date: [],
  number: ["min", "max", "step", "decimals"],
  rating: ["max"],
  time: ["min", "max"],
  text_block: [],
};

/** Types whose config keys (`min`, `max`…) mean something else in other types: start afresh. */
const RESET_ON_CHANGE: QuestionType[] = [
  "linear_scale",
  "rating",
  "time",
  "number",
];

/** Config of a question just created with this type. */
export const defaultConfig = (
  type: QuestionType,
  label = "",
  random?: () => number,
): QuestionConfig => {
  if (isChoiceType(type)) {
    return { options: [{ id: newOptionId([], random), label }] };
  }
  if (type === "linear_scale") {
    return { min: 1, max: 5, min_label: "", max_label: "" };
  }
  if (type === "rating") {
    return { max: 5 };
  }
  return {};
};

/**
 * Config to send when changing the type of a question: keeps the options the new type knows,
 * and gives a default one when the new type needs a config the old one lacked.
 */
export const configForTypeChange = (
  from: QuestionType,
  to: QuestionType,
  config: QuestionConfig,
  firstOptionLabel = "",
  random?: () => number,
): QuestionConfig => {
  const known = CONFIG_KEYS[to];
  const kept = Object.fromEntries(
    Object.entries(config).filter(([key]) => known.includes(key)),
  );
  const needsDefault =
    (isChoiceType(to) && getOptions(kept).length === 0) ||
    (RESET_ON_CHANGE.includes(to) && from !== to);
  return needsDefault ? defaultConfig(to, firstOptionLabel, random) : kept;
};

/** Keep the selection bounds of a multiple choice within its number of options. */
export const normalizeChoiceConfig = (
  type: QuestionType,
  config: QuestionConfig,
): QuestionConfig => {
  if (type !== "multiple_choice") {
    return config;
  }
  const count = getOptions(config).length;
  const next = { ...config };
  for (const key of ["min_selected", "max_selected"]) {
    const value = next[key];
    if (typeof value === "number" && value > count) {
      next[key] = count >= 1 ? count : null;
    }
  }
  const { min_selected: low, max_selected: high } = next;
  if (typeof low === "number" && typeof high === "number" && low > high) {
    next.min_selected = high;
  }
  return next;
};

/** A change the backend would reject (an option with an empty label) is kept local. */
export const isSavable = (patch: Partial<Question>): boolean =>
  getOptions(patch.config ?? {}).every((option) => option.label.trim() !== "");

/** Move the item at `from` so it ends up at index `to`. */
export const moveItem = <T>(items: T[], from: number, to: number): T[] => {
  if (
    from === to ||
    from < 0 ||
    to < 0 ||
    from >= items.length ||
    to >= items.length
  ) {
    return items;
  }
  const next = [...items];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
};

/** 1-based number of answerable questions, "" for text blocks. */
export const questionNumbers = (
  questions: Question[],
): Record<string, number> => {
  const numbers: Record<string, number> = {};
  let n = 0;
  for (const question of questions) {
    if (question.type !== "text_block") {
      n += 1;
      numbers[question.id] = n;
    }
  }
  return numbers;
};
