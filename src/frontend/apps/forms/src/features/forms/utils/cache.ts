import { Form, Question } from "../api/types";

/** Questions sorted by position, with positions renumbered 0..n-1. */
export const normalizePositions = (questions: Question[]): Question[] =>
  [...questions]
    .sort((a, b) => a.position - b.position)
    .map((question, position) => ({ ...question, position }));

/**
 * Replace the question with the same id, or insert it at its `position` (shifting the
 * following ones), as the backend does on create and duplicate.
 */
export const upsertQuestion = (
  questions: Question[],
  question: Question,
): Question[] => {
  if (questions.some((q) => q.id === question.id)) {
    return normalizePositions(
      questions.map((q) => (q.id === question.id ? question : q)),
    );
  }
  const sorted = normalizePositions(questions);
  const index = Math.min(Math.max(question.position, 0), sorted.length);
  return [...sorted.slice(0, index), question, ...sorted.slice(index)].map(
    (q, position) => ({ ...q, position }),
  );
};

export const removeQuestion = (
  questions: Question[],
  id: string,
): Question[] => normalizePositions(questions.filter((q) => q.id !== id));

/** Order questions by the ids of `order`; ids missing from it keep their relative order, last. */
export const reorderQuestions = (
  questions: Question[],
  order: string[],
): Question[] => {
  const rank = (id: string) => {
    const index = order.indexOf(id);
    return index === -1 ? order.length : index;
  };
  return [...normalizePositions(questions)]
    .sort((a, b) => rank(a.id) - rank(b.id))
    .map((q, position) => ({ ...q, position }));
};

/** Any draft write makes the form differ from its published version. */
export const withDraftRevision = (form: Form, draftRevision: number): Form => ({
  ...form,
  draft_revision: draftRevision,
  has_unpublished_changes: true,
});
