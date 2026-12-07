export const SUBMITTED_PERIODS = ["all", "24h", "7d", "30d"] as const;
export type SubmittedPeriod = (typeof SUBMITTED_PERIODS)[number];

const PERIOD_HOURS: Record<Exclude<SubmittedPeriod, "all">, number> = {
  "24h": 24,
  "7d": 7 * 24,
  "30d": 30 * 24,
};

/** The `submitted_after` ISO datetime of a period, or undefined for "all time". */
export const periodToSubmittedAfter = (
  period: SubmittedPeriod,
  now: Date = new Date(),
): string | undefined => {
  if (period === "all") {
    return undefined;
  }
  return new Date(
    now.getTime() - PERIOD_HOURS[period] * 60 * 60 * 1000,
  ).toISOString();
};
