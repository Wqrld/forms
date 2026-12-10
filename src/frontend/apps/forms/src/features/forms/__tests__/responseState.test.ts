import {
  formatDateTime,
  formatShortDate,
  fromLocalInput,
  isLimitedByRules,
  readState,
  statusLabel,
  toLocalInput,
} from "../utils/responseState";

describe("response state", () => {
  it("labels each effective state", () => {
    expect(statusLabel({ status: "draft", response_state: "draft" })).toEqual({
      type: "info",
      key: "form.status.draft",
    });
    expect(
      statusLabel({ status: "published", response_state: "open" }).key,
    ).toBe("form.status.accepting");
    expect(
      statusLabel({
        status: "published",
        response_state: "not_yet_open",
        opens_at: "2026-01-12T09:00:00Z",
      }),
    ).toEqual({
      type: "info",
      key: "form.status.not_yet_open",
      date: "2026-01-12T09:00:00Z",
    });
    expect(
      statusLabel({
        status: "published",
        response_state: "closed_schedule",
        closes_at: "2026-02-01T00:00:00Z",
      }).date,
    ).toBe("2026-02-01T00:00:00Z");
    expect(
      statusLabel({ status: "published", response_state: "closed_full" }),
    ).toEqual({ type: "neutral", key: "form.status.closed_full" });
    expect(
      statusLabel({ status: "published", response_state: "closed_manual" }).key,
    ).toBe("form.status.closed");
  });

  it("falls back on the legacy fields without a computed state", () => {
    expect(readState({ status: "draft" })).toBe("draft");
    expect(readState({ status: "published", accepting_responses: true })).toBe(
      "open",
    );
    expect(readState({ status: "published", accepting_responses: false })).toBe(
      "closed_manual",
    );
    expect(readState({ status: "closed", accepting_responses: true })).toBe(
      "closed_manual",
    );
  });

  it("tells the closures that come from the rules", () => {
    expect(
      isLimitedByRules({ status: "published", response_state: "closed_full" }),
    ).toBe(true);
    expect(
      isLimitedByRules({
        status: "published",
        response_state: "closed_manual",
      }),
    ).toBe(false);
  });
});

describe("date formatting", () => {
  it("formats a date and time in the language and time zone", () => {
    const iso = "2026-01-12T09:00:00Z";
    expect(formatDateTime(iso, "en", "UTC")).toBe("Mon, Jan 12, 09:00 AM");
    expect(formatDateTime(iso, "fr", "UTC")).toMatch(
      /lun\.? 12 janv\.?,? 09:00/,
    );
    expect(formatDateTime(iso, "en", "Asia/Tokyo")).toContain("06:00 PM");
  });

  it("shows the year only when it is not the current one", () => {
    const now = new Date("2026-06-01T00:00:00Z");
    expect(formatShortDate("2026-01-12T09:00:00Z", "en", now, "UTC")).toBe(
      "Jan 12",
    );
    expect(formatShortDate("2027-01-12T09:00:00Z", "en", now, "UTC")).toBe(
      "Jan 12, 2027",
    );
  });

  it("converts to and from the datetime-local value", () => {
    const local = toLocalInput("2026-01-12T09:30:00Z");
    expect(local).toMatch(/^2026-01-12T\d\d:30$|^2026-01-1[123]T/);
    expect(fromLocalInput(local)).toBe("2026-01-12T09:30:00.000Z");
    expect(toLocalInput(null)).toBe("");
    expect(fromLocalInput("")).toBeNull();
    expect(fromLocalInput("garbage")).toBeNull();
  });
});
