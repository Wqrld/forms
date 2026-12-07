import { trashDaysLeft } from "../utils/trash";

describe("trashDaysLeft", () => {
  const now = new Date("2026-03-31T12:00:00Z");

  it("counts the full cutoff for a form deleted just now", () => {
    expect(trashDaysLeft("2026-03-31T11:00:00Z", 30, now)).toBe(30);
  });

  it("subtracts the whole days elapsed", () => {
    expect(trashDaysLeft("2026-03-21T12:00:00Z", 30, now)).toBe(20);
    expect(trashDaysLeft("2026-03-21T13:00:00Z", 30, now)).toBe(21);
  });

  it("never goes below zero", () => {
    expect(trashDaysLeft("2025-01-01T00:00:00Z", 30, now)).toBe(0);
  });
});
