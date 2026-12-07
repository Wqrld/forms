/** Days the trash keeps a form (the backend default `TRASHBIN_CUTOFF_DAYS`). */
export const TRASHBIN_CUTOFF_DAYS = 30;

const DAY_MS = 24 * 3600 * 1000;

/** Whole days left before a form deleted at `deletedAt` is erased for good (never below 0). */
export const trashDaysLeft = (
  deletedAt: string,
  cutoffDays: number = TRASHBIN_CUTOFF_DAYS,
  now: Date = new Date(),
): number => {
  const elapsed = now.getTime() - new Date(deletedAt).getTime();
  return Math.max(0, cutoffDays - Math.floor(elapsed / DAY_MS));
};
