import { FormSettings, ResponseReach } from "@/features/forms/api/types";

export type CollectEmail = "none" | "verified" | "input";
export type SendCopy = "off" | "opt_in" | "always";

/** Typed view of the `FormSettings` of the backend (defaults as in `core/models.py`). */
export type Settings = {
  collect_email: CollectEmail;
  send_respondent_copy: SendCopy;
  limit_one_response: boolean;
  confirmation_message: string;
  allow_submit_another: boolean;
  closed_message: string;
  privacy_notice: string;
  hidden_fields: string[];
};

export const DEFAULT_SETTINGS: Settings = {
  collect_email: "none",
  send_respondent_copy: "off",
  limit_one_response: false,
  confirmation_message: "",
  allow_submit_another: true,
  closed_message: "",
  privacy_notice: "",
  hidden_fields: [],
};

export const readSettings = (raw: FormSettings): Settings => ({
  ...DEFAULT_SETTINGS,
  ...(raw as Partial<Settings>),
});

/** Respondent copies are only sent to verified addresses, i.e. those taken from the sign-in. */
export const canSendCopy = (settings: Pick<Settings, "collect_email">) =>
  settings.collect_email === "verified";

/** Anyone can answer a public form without signing in, unless verified emails are collected. */
export const requiresSignIn = (
  reach: ResponseReach,
  settings: Pick<Settings, "collect_email">,
) => reach !== "public" || settings.collect_email === "verified";

/** "Limit to one response" can only be enforced on signed-in respondents. */
export const limitIsBestEffort = (
  reach: ResponseReach,
  settings: Pick<Settings, "collect_email">,
) => !requiresSignIn(reach, settings);

/**
 * The settings patch to send for a change, with the knock-on changes: copies are switched off
 * when the emails stop being verified, as they could not be sent anyway.
 */
export const settingsPatch = (
  current: Settings,
  change: Partial<Settings>,
): Partial<Settings> => {
  const next = { ...current, ...change };
  if (!canSendCopy(next) && next.send_respondent_copy !== "off") {
    return { ...change, send_respondent_copy: "off" };
  }
  return change;
};
