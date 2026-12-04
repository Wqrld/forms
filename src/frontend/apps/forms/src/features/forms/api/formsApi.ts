import { fetchAPI } from "@/features/api/fetchApi";
import { APIError } from "@/features/api/APIError";
import {
  Form,
  FormListItem,
  FormPatch,
  FormScope,
  FormsFilters,
  Paginated,
  Question,
  QuestionInput,
  WithDraftRevision,
} from "./types";

const json = (body: unknown) => JSON.stringify(body);

export const getForms = async (
  scope: FormScope,
  filters: FormsFilters = {},
  page = 1,
): Promise<Paginated<FormListItem>> => {
  const params: Record<string, string | number> = { scope, page };
  if (filters.title) {
    params.title = filters.title;
  }
  if (filters.ordering) {
    params.ordering = filters.ordering;
  }
  const response = await fetchAPI("forms/", { params });
  return response.json();
};

export const getForm = async (id: string): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/`);
  return response.json();
};

export const createForm = async (title?: string): Promise<Form> => {
  const response = await fetchAPI("forms/", {
    method: "POST",
    body: json(title ? { title } : {}),
  });
  return response.json();
};

/** `revision` is sent as `If-Match`: the backend answers 412 `draft_conflict` if outdated. */
export const patchForm = async (
  id: string,
  patch: FormPatch,
  revision: number,
): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/`, {
    method: "PATCH",
    headers: { "If-Match": String(revision) },
    body: json(patch),
  });
  return response.json();
};

export const deleteForm = async (id: string): Promise<void> => {
  await fetchAPI(`forms/${id}/`, { method: "DELETE" });
};

export const duplicateForm = async (id: string): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/duplicate/`, { method: "POST" });
  return response.json();
};

export const setFormFavorite = async (
  id: string,
  favorite: boolean,
): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/favorite/`, {
    method: favorite ? "POST" : "DELETE",
  });
  return response.json();
};

export const publishForm = async (id: string): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/publish/`, { method: "POST" });
  return response.json();
};

export const discardFormChanges = async (id: string): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/discard-changes/`, {
    method: "POST",
  });
  return response.json();
};

export const toggleFormAccepting = async (
  id: string,
  accepting: boolean,
): Promise<Form> => {
  const response = await fetchAPI(`forms/${id}/toggle-accepting/`, {
    method: "POST",
    body: json({ accepting_responses: accepting }),
  });
  return response.json();
};

/** Question writes. `revision` is optional `If-Match` (412 `draft_conflict` if outdated). */
const questionHeaders = (revision?: number) =>
  revision === undefined ? undefined : { "If-Match": String(revision) };

export const createQuestion = async (
  formId: string,
  data: QuestionInput & { type: Question["type"]; position?: number },
  revision?: number,
): Promise<WithDraftRevision<Question>> => {
  const response = await fetchAPI(`forms/${formId}/questions/`, {
    method: "POST",
    headers: questionHeaders(revision),
    body: json(data),
  });
  return response.json();
};

export const patchQuestion = async (
  formId: string,
  questionId: string,
  data: QuestionInput,
  revision?: number,
): Promise<WithDraftRevision<Question>> => {
  const response = await fetchAPI(`forms/${formId}/questions/${questionId}/`, {
    method: "PATCH",
    headers: questionHeaders(revision),
    body: json(data),
  });
  return response.json();
};

export const deleteQuestion = async (
  formId: string,
  questionId: string,
  revision?: number,
): Promise<WithDraftRevision> => {
  const response = await fetchAPI(`forms/${formId}/questions/${questionId}/`, {
    method: "DELETE",
    headers: questionHeaders(revision),
  });
  return response.json();
};

export const duplicateQuestion = async (
  formId: string,
  questionId: string,
  revision?: number,
): Promise<WithDraftRevision<Question>> => {
  const response = await fetchAPI(
    `forms/${formId}/questions/${questionId}/duplicate/`,
    { method: "POST", headers: questionHeaders(revision) },
  );
  return response.json();
};

export const reorderQuestions = async (
  formId: string,
  order: string[],
  revision?: number,
): Promise<WithDraftRevision> => {
  const response = await fetchAPI(`forms/${formId}/questions/reorder/`, {
    method: "POST",
    headers: questionHeaders(revision),
    body: json({ order }),
  });
  return response.json();
};

/** The draft was changed elsewhere since the revision the client holds (HTTP 412). */
export const isDraftConflict = (error: unknown): boolean =>
  error instanceof APIError && error.code === 412;
