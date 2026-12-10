import {
  buildNumberColumns,
  formatStat,
  buildBars,
  buildHistogram,
  formatDate,
  groupDates,
  percent,
  scale,
} from "../components/charts/chartData";

describe("percent and scale", () => {
  it("rounds to whole percents and handles an empty total", () => {
    expect(percent(1, 3)).toBe(33);
    expect(percent(2, 3)).toBe(67);
    expect(percent(5, 0)).toBe(0);
  });

  it("scales against the max with a visible minimum for non-zero values", () => {
    expect(scale(10, 10)).toBe(100);
    expect(scale(1, 1000)).toBe(1);
    expect(scale(0, 10)).toBe(0);
    expect(scale(3, 0)).toBe(0);
  });
});

describe("buildBars", () => {
  it("computes widths relative to the longest bar and percents of the total", () => {
    const bars = buildBars(
      [
        { key: "a", label: "A", count: 20 },
        { key: "b", label: "B", count: 10 },
        { key: "c", label: "C", count: 0 },
      ],
      40,
    );
    expect(bars.map((b) => b.width)).toEqual([100, 50, 0]);
    expect(bars.map((b) => b.percent)).toEqual([50, 25, 0]);
  });

  it("copes with no data", () => {
    expect(buildBars([], 0)).toEqual([]);
    expect(buildBars([{ key: "a", label: "A", count: 0 }], 0)[0]).toMatchObject(
      {
        width: 0,
        percent: 0,
      },
    );
  });

  it("allows multiple choice shares above 100% in total", () => {
    const bars = buildBars(
      [
        { key: "a", label: "A", count: 8 },
        { key: "b", label: "B", count: 7 },
      ],
      10,
    );
    expect(bars.reduce((sum, b) => sum + b.percent, 0)).toBe(150);
  });
});

describe("buildHistogram", () => {
  it("keeps empty buckets over the whole range, in numeric order", () => {
    const columns = buildHistogram(
      { "0": 0, "1": 4, "2": 0, "10": 8, "3": 0 },
      12,
    );
    expect(columns.map((c) => c.step)).toEqual([
      0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
    ]);
    expect(columns[10]).toMatchObject({ count: 8, height: 100, percent: 67 });
    expect(columns[1]).toMatchObject({ count: 4, height: 50, percent: 33 });
    expect(columns[5]).toMatchObject({ count: 0, height: 0 });
  });

  it("returns zero-height columns when nobody answered", () => {
    const columns = buildHistogram({ "1": 0, "2": 0, "3": 0 }, 0);
    expect(columns).toHaveLength(3);
    expect(columns.every((c) => c.height === 0 && c.percent === 0)).toBe(true);
  });

  it("ignores non numeric keys and handles an empty distribution", () => {
    expect(buildHistogram({}, 0)).toEqual([]);
    expect(buildHistogram({ x: 3 }, 3)).toEqual([]);
  });
});

describe("dates", () => {
  it("groups identical dates, most recent first", () => {
    expect(groupDates(["2026-01-02", "2026-03-01", "2026-01-02"])).toEqual([
      { value: "2026-03-01", count: 1 },
      { value: "2026-01-02", count: 2 },
    ]);
  });

  it("formats ISO dates without timezone drift and keeps other values", () => {
    expect(formatDate("2026-01-01", "en")).toContain("2026");
    expect(formatDate("2026-01-01", "en")).toContain("1");
    expect(formatDate("not a date", "en")).toBe("not a date");
  });
});

describe("buildNumberColumns", () => {
  it("labels single values and ranges, with heights relative to the tallest", () => {
    const single = buildNumberColumns(
      [
        { from: 1, to: 1, count: 1 },
        { from: 2, to: 2, count: 3 },
      ],
      4,
      "en",
    );
    expect(single.map((c) => c.label)).toEqual(["1", "2"]);
    expect(single.map((c) => c.height)).toEqual([33.3, 100]);
    expect(single[1].percent).toBe(75);

    const [range] = buildNumberColumns(
      [{ from: 0, to: 10.5, count: 2 }],
      2,
      "fr",
    );
    expect(range.range).toBe("0 – 10,5");
    expect(range.label).toBe("0");
  });

  it("formats statistics with at most two decimals", () => {
    expect(formatStat(2.3333, "en")).toBe("2.33");
    expect(formatStat(2.5, "fr")).toBe("2,5");
    expect(formatStat(1500, "en")).toBe("1,500");
  });
});
