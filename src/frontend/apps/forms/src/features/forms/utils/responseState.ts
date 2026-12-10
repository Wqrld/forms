import { FormStatus, ResponseState } from "../api/types";

export type StateSource = {
  status: FormStatus;
  accepting_responses?: boolean;
  response_state?: ResponseState;
  opens_at?: string | null;
  closes_at?: string | null;
};

export type StatusLabel = {
  type: "info" | "success" | "neutral";
  /** i18n key, with its `date` parameter when it has one. */
  key: string;
  date?: string;
};

/** The state, falling back on the legacy fields for data cached before `response_state`. */
export const readState = (form: StateSource): ResponseState => {
  if (form.response_state) {
    return form.response_state;
  }
  if (form.status === "draft") {
    return "draft";
  }
  return form.status === "published" && form.accepting_responses
    ? "open"
    : "closed_manual";
};

/** What the status badges show: a colour, a translation key and the date it mentions. */
export const statusLabel = (form: StateSource): StatusLabel => {
  switch (readState(form)) {
    case "draft":
      return { type: "info", key: "form.status.draft" };
    case "open":
      return { type: "success", key: "form.status.accepting" };
    case "not_yet_open":
      return {
        type: "info",
        key: "form.status.not_yet_open",
        date: form.opens_at ?? undefined,
      };
    case "closed_schedule":
      return {
        type: "neutral",
        key: "form.status.closed_schedule",
        date: form.closes_at ?? undefined,
      };
    case "closed_full":
      return { type: "neutral", key: "form.status.closed_full" };
    default:
      return { type: "neutral", key: "form.status.closed" };
  }
};

/** Whether the form is closed or not yet open because of its schedule or limit (not the switch). */
export const isLimitedByRules = (form: StateSource): boolean =>
  ["not_yet_open", "closed_schedule", "closed_full"].includes(readState(form));

/**
 * "Mon 12 Jan, 09:00" in the given language and time zone (the browser's by default), with the
 * year when it is not the current one.
 */
export const formatDateTime = (
  iso: string,
  language: string,
  timeZone?: string,
  now: Date = new Date(),
): string => {
  const date = new Date(iso);
  return new Intl.DateTimeFormat(language, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: date.getFullYear() === now.getFullYear() ? undefined : "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  }).format(date);
};

/** "12 Jan" (with the year when it is not the current one). */
export const formatShortDate = (
  iso: string,
  language: string,
  now: Date = new Date(),
  timeZone?: string,
): string => {
  const date = new Date(iso);
  return new Intl.DateTimeFormat(language, {
    day: "numeric",
    month: "short",
    year: date.getFullYear() === now.getFullYear() ? undefined : "numeric",
    timeZone,
  }).format(date);
};

/** The text of the status badge: the label of the state with its date in the language. */
export const statusText = (
  form: StateSource,
  t: (key: string, options?: Record<string, unknown>) => string,
  language: string,
): string => {
  const { key, date } = statusLabel(form);
  const format =
    key === "form.status.not_yet_open" ? formatDateTime : formatShortDate;
  return t(key, { date: date ? format(date, language) : undefined });
};

const pad = (value: number) => String(value).padStart(2, "0");

/** ISO instant to the value of an `<input type="datetime-local">` (local time, to the minute). */
export const toLocalInput = (iso: string | null | undefined): string => {
  if (!iso) {
    return "";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

/** Value of a `datetime-local` input (local time) to an ISO instant, null when empty. */
export const fromLocalInput = (value: string): string | null => {
  if (!value) {
    return null;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
};

/** Name of the time zone of the browser, e.g. "Europe/Paris". */
export const browserTimeZone = (): string =>
  Intl.DateTimeFormat().resolvedOptions().timeZone;
