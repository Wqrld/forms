import { Question } from "@/features/forms/api/types";

/**
 * One row of the outline. Flat for now: when pages land (doc 10) a page becomes an item of
 * kind "page" that precedes its questions, and the panel indents what follows it.
 */
export type OutlineItem = {
  id: string;
  kind: "question" | "text_block";
  /** Question number, absent for non-answerable blocks. */
  number?: number;
  label: string;
  /** True when `label` is a fallback (the question has no title yet). */
  placeholder: boolean;
};

/** Text shown for a block: its first non-empty title line, else a fallback by kind. */
export const outlineLabel = (
  question: Pick<Question, "title" | "type">,
  fallbacks: { untitled: string; typeLabel: string },
): { label: string; placeholder: boolean } => {
  const title = question.title
    .split("\n")
    .map((line) => line.trim())
    .find(Boolean);
  if (title) {
    return { label: title, placeholder: false };
  }
  return {
    label:
      question.type === "text_block" ? fallbacks.typeLabel : fallbacks.untitled,
    placeholder: true,
  };
};

export const buildOutline = (
  questions: Question[],
  numbers: Record<string, number>,
  fallbacks: {
    untitled: string;
    typeLabel: (type: Question["type"]) => string;
  },
): OutlineItem[] =>
  questions.map((question) => ({
    id: question.id,
    kind: question.type === "text_block" ? "text_block" : "question",
    number: numbers[question.id],
    ...outlineLabel(question, {
      untitled: fallbacks.untitled,
      typeLabel: fallbacks.typeLabel(question.type),
    }),
  }));

/**
 * Item to highlight: the selected one while it is in view, otherwise the first block of the
 * document that is in view, otherwise the previous choice (kept while nothing is in view, e.g.
 * between two tall blocks) as long as it still exists.
 */
export const pickActiveId = (
  order: string[],
  visible: ReadonlySet<string>,
  selectedId: string | null,
  previousId: string | null,
): string | null => {
  if (selectedId && visible.has(selectedId)) {
    return selectedId;
  }
  const first = order.find((id) => visible.has(id));
  if (first) {
    return first;
  }
  if (previousId && order.includes(previousId)) {
    return previousId;
  }
  return null;
};
