import { Question } from "@/features/forms/api/types";

/** A question as frozen in a published version (the draft `position` is not needed). */
export type PublicQuestion = Omit<Question, "position" | "key"> & {
  position?: number;
  /** Missing on versions published before question keys existed. */
  key?: string | null;
};

export type RespondReason =
  | "closed"
  | "not_yet_open"
  | "login_required"
  | "not_invited"
  | "already_responded";

export type PublicSettings = {
  collect_email?: "none" | "verified" | "input";
  send_respondent_copy?: "off" | "opt_in" | "always";
  limit_one_response?: boolean;
  confirmation_message?: string;
  allow_submit_another?: boolean;
  privacy_notice?: string;
  /** Missing on versions published before hidden fields existed. */
  hidden_fields?: string[];
};

/**
 * `GET /public/forms/{slug}/`. For `login_required` / `not_invited` the schema only holds the
 * title: the questions of a restricted form are not for everybody.
 */
export type PublicForm = {
  version: number;
  schema: {
    title: string;
    description?: string;
    settings?: PublicSettings;
    questions?: PublicQuestion[];
  };
  can_respond: boolean;
  reason: RespondReason | null;
  closed_message?: string;
  /** Why a `closed` form is closed: the switch, the schedule or the limit of responses. */
  closed_reason?: "manual" | "schedule" | "full";
  /** The opening date of a `not_yet_open` form. */
  opens_at?: string | null;
  user_email?: string;
};

/** Answer value as sent to the API, by question type. */
export type AnswerValue =
  | string
  | number
  | { option: string }
  | { other: string }
  | { options: string[]; other?: string };

export type ResponseSubmit = {
  version: number;
  answers: Record<string, AnswerValue>;
  respondent_email?: string;
  /** Ticked "send me a copy" (`send_respondent_copy` = `opt_in`). */
  send_copy?: boolean;
  /** Values of the hidden fields read from the URL. */
  hidden?: Record<string, string>;
  /** Honeypot: humans leave it empty. */
  hp_trap: string;
};

export type ResponseConfirmation = { confirmation_message: string };
