import { periodToSubmittedAfter } from "../utils/filters";

const now = new Date("2026-03-31T12:00:00.000Z");

describe("periodToSubmittedAfter", () => {
  it("has no lower bound for all time", () => {
    expect(periodToSubmittedAfter("all", now)).toBeUndefined();
  });

  it("goes back 24 hours, 7 days and 30 days", () => {
    expect(periodToSubmittedAfter("24h", now)).toBe("2026-03-30T12:00:00.000Z");
    expect(periodToSubmittedAfter("7d", now)).toBe("2026-03-24T12:00:00.000Z");
    expect(periodToSubmittedAfter("30d", now)).toBe("2026-03-01T12:00:00.000Z");
  });
});
