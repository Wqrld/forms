import {
  DEFAULT_SETTINGS,
  canSendCopy,
  limitIsBestEffort,
  readSettings,
  requiresSignIn,
  settingsPatch,
} from "../utils/settingsRules";

describe("settings rules", () => {
  it("fills missing settings with the defaults", () => {
    expect(readSettings({ collect_email: "input" }).allow_submit_another).toBe(
      true,
    );
    expect(readSettings({})).toEqual(DEFAULT_SETTINGS);
  });

  it("only allows copies with verified emails", () => {
    expect(canSendCopy({ collect_email: "verified" })).toBe(true);
    expect(canSendCopy({ collect_email: "input" })).toBe(false);
    expect(canSendCopy({ collect_email: "none" })).toBe(false);
  });

  it("knows when respondents have to sign in", () => {
    expect(requiresSignIn("public", { collect_email: "none" })).toBe(false);
    expect(requiresSignIn("public", { collect_email: "verified" })).toBe(true);
    expect(requiresSignIn("authenticated", { collect_email: "none" })).toBe(
      true,
    );
    expect(limitIsBestEffort("public", { collect_email: "input" })).toBe(true);
    expect(limitIsBestEffort("restricted", { collect_email: "none" })).toBe(
      false,
    );
  });

  it("switches copies off when the emails stop being verified", () => {
    const current = {
      ...DEFAULT_SETTINGS,
      collect_email: "verified" as const,
      send_respondent_copy: "always" as const,
    };
    expect(settingsPatch(current, { collect_email: "none" })).toEqual({
      collect_email: "none",
      send_respondent_copy: "off",
    });
    expect(settingsPatch(current, { limit_one_response: true })).toEqual({
      limit_one_response: true,
    });
  });
});
