// Pure data -> geometry helpers of the summary charts (no React, unit-tested).

export type BarDatum = { key: string; label: string; count: number };
export type Bar = BarDatum & {
  /** Share of the answered total, rounded to a whole percent. */
  percent: number;
  /** Bar length relative to the longest bar, 0-100 (one decimal). */
  width: number;
};

/** Whole percent of `count` in `total` (0 when there is nothing to divide by). */
export const percent = (count: number, total: number): number =>
  total > 0 ? Math.round((count / total) * 100) : 0;

const oneDecimal = (value: number): number => Math.round(value * 10) / 10;

/** Scale `value` against `max` to 0-100; non-zero values keep a visible minimum of 1%. */
export const scale = (value: number, max: number): number => {
  if (max <= 0 || value <= 0) {
    return 0;
  }
  return Math.max(1, oneDecimal((value / max) * 100));
};

/** Bars of a choice question: lengths relative to the longest, percentages of `total`. */
export const buildBars = (data: BarDatum[], total: number): Bar[] => {
  const max = Math.max(0, ...data.map((d) => d.count));
  return data.map((d) => ({
    ...d,
    percent: percent(d.count, total),
    width: scale(d.count, max),
  }));
};

export type Column = {
  step: number;
  count: number;
  /** Column height relative to the tallest, 0-100. */
  height: number;
  percent: number;
};

/**
 * Histogram columns over the whole scale: every step from the smallest to the largest known
 * step is present, empty ones included. Steps of `distribution` that are not numbers are ignored.
 */
export const buildHistogram = (
  distribution: Record<string, number>,
  total: number,
): Column[] => {
  const counts = new Map<number, number>();
  Object.entries(distribution).forEach(([key, count]) => {
    const step = Number(key);
    if (key.trim() !== "" && Number.isInteger(step)) {
      counts.set(step, count);
    }
  });
  if (counts.size === 0) {
    return [];
  }
  const steps = [...counts.keys()];
  const first = Math.min(...steps);
  const last = Math.max(...steps);
  const max = Math.max(0, ...counts.values());
  const columns: Column[] = [];
  for (let step = first; step <= last; step += 1) {
    const count = counts.get(step) ?? 0;
    columns.push({
      step,
      count,
      height: scale(count, max),
      percent: percent(count, total),
    });
  }
  return columns;
};

export type DateGroup = { value: string; count: number };

/** Distinct date answers with how many times each was given, most recent first. */
export const groupDates = (answers: string[]): DateGroup[] => {
  const counts = new Map<string, number>();
  answers.forEach((answer) =>
    counts.set(answer, (counts.get(answer) ?? 0) + 1),
  );
  return [...counts.entries()]
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => (a.value < b.value ? 1 : a.value > b.value ? -1 : 0));
};

/** Format a `YYYY-MM-DD` answer for display, falling back to the raw value. */
export const formatDate = (value: string, locale: string): string => {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) {
    return value;
  }
  const date = new Date(
    Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])),
  );
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  try {
    return new Intl.DateTimeFormat(locale, {
      dateStyle: "medium",
      timeZone: "UTC",
    }).format(date);
  } catch {
    return value;
  }
};

export type NumberBin = { from: number; to: number; count: number };
export type NumberColumn = {
  /** Axis label: the value of a single-value bin, the lower bound of a range. */
  label: string;
  /** Text read for the bin: `3` or `10 – 20`. */
  range: string;
  count: number;
  height: number;
  percent: number;
};

/** A number for display, in the locale, at most 2 decimals. */
export const formatStat = (value: number, locale?: string): string => {
  try {
    return new Intl.NumberFormat(locale, { maximumFractionDigits: 2 }).format(
      value,
    );
  } catch {
    return String(value);
  }
};

/** Histogram columns of the bins of a number summary. */
export const buildNumberColumns = (
  bins: NumberBin[],
  total: number,
  locale?: string,
): NumberColumn[] => {
  const max = Math.max(0, ...bins.map((bin) => bin.count));
  return bins.map((bin) => ({
    label: formatStat(bin.from, locale),
    range:
      bin.from === bin.to
        ? formatStat(bin.from, locale)
        : `${formatStat(bin.from, locale)} – ${formatStat(bin.to, locale)}`,
    count: bin.count,
    height: scale(bin.count, max),
    percent: percent(bin.count, total),
  }));
};
