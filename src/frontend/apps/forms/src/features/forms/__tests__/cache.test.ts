import { Question } from "../api/types";
import {
  removeQuestion,
  reorderQuestions,
  upsertQuestion,
} from "../utils/cache";
import { formatRelativeDate } from "../utils/date";

const q = (id: string, position: number, title = id): Question => ({
  id,
  position,
  type: "short_text",
  title,
  description: "",
  required: false,
  config: {},
  key: null,
  validation: null,
});

const ids = (questions: Question[]) => questions.map((x) => x.id);

describe("question cache helpers", () => {
  const base = [q("a", 0), q("b", 1), q("c", 2)];

  it("inserts a new question at its position and renumbers", () => {
    const result = upsertQuestion(base, q("d", 1));
    expect(ids(result)).toEqual(["a", "d", "b", "c"]);
    expect(result.map((x) => x.position)).toEqual([0, 1, 2, 3]);
  });

  it("appends a question whose position is past the end", () => {
    expect(ids(upsertQuestion(base, q("d", 9)))).toEqual(["a", "b", "c", "d"]);
  });

  it("replaces an existing question in place", () => {
    const result = upsertQuestion(base, q("b", 1, "new"));
    expect(ids(result)).toEqual(["a", "b", "c"]);
    expect(result[1].title).toBe("new");
  });

  it("removes a question and closes the gap", () => {
    const result = removeQuestion(base, "b");
    expect(ids(result)).toEqual(["a", "c"]);
    expect(result.map((x) => x.position)).toEqual([0, 1]);
  });

  it("reorders by id", () => {
    const result = reorderQuestions(base, ["c", "a", "b"]);
    expect(ids(result)).toEqual(["c", "a", "b"]);
    expect(result.map((x) => x.position)).toEqual([0, 1, 2]);
  });
});

describe("formatRelativeDate", () => {
  const now = new Date("2026-01-10T12:00:00Z");
  it("formats minutes and days", () => {
    expect(formatRelativeDate("2026-01-10T11:57:00Z", "en", now)).toBe(
      "3 minutes ago",
    );
    expect(formatRelativeDate("2026-01-08T12:00:00Z", "en", now)).toBe(
      "2 days ago",
    );
  });
});
