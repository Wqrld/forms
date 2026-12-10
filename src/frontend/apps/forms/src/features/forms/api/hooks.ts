import {
  InfiniteData,
  QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import * as api from "./formsApi";
import {
  Form,
  FormListItem,
  FormPatch,
  FormScope,
  FormsFilters,
  Paginated,
  Question,
  ExportFormat,
  ResponseFilters,
  ResponseRow,
  QuestionInput,
  WithDraftRevision,
} from "./types";
import {
  removeQuestion,
  reorderQuestions,
  upsertQuestion,
  withDraftRevision,
} from "../utils/cache";

export const formKeys = {
  all: ["forms"] as const,
  lists: () => [...formKeys.all, "list"] as const,
  list: (scope: FormScope, filters: FormsFilters) =>
    [...formKeys.lists(), scope, filters] as const,
  trashbin: () => [...formKeys.all, "trashbin"] as const,
  detail: (id: string) => [...formKeys.all, "detail", id] as const,
  responses: (id: string) => [...formKeys.all, "responses", id] as const,
  responsesList: (id: string) => [...formKeys.responses(id), "list"] as const,
  responsesSummary: (id: string) =>
    [...formKeys.responses(id), "summary"] as const,
  questionTexts: (id: string, questionId: string, search: string) =>
    [...formKeys.responses(id), "texts", questionId, search] as const,
  response: (id: string, responseId: string) =>
    [...formKeys.responses(id), "detail", responseId] as const,
};

/** Paginated list of forms; `fetchNextPage` loads the following page. */
export const useForms = (
  scope: FormScope,
  filters: FormsFilters = {},
  enabled = true,
) => {
  return useInfiniteQuery({
    enabled,
    queryKey: formKeys.list(scope, filters),
    queryFn: ({ pageParam }) => api.getForms(scope, filters, pageParam),
    initialPageParam: 1,
    getNextPageParam: (last, pages) =>
      last.next ? pages.length + 1 : undefined,
  });
};

/** Paginated list of the forms in the trash. */
export const useTrashbin = (enabled = true) => {
  return useInfiniteQuery({
    enabled,
    queryKey: formKeys.trashbin(),
    queryFn: ({ pageParam }) => api.getTrashbin(pageParam),
    initialPageParam: 1,
    getNextPageParam: (last, pages) =>
      last.next ? pages.length + 1 : undefined,
  });
};

/** Flatten the pages of `useForms` / `useTrashbin`. */
export const flattenForms = (
  data: InfiniteData<Paginated<FormListItem>> | undefined,
): FormListItem[] => data?.pages.flatMap((page) => page.results) ?? [];

export const useForm = (id: string | undefined) => {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: formKeys.detail(id ?? ""),
    queryFn: async () => {
      const fetched = await api.getForm(id!);
      // A refetch started before a draft write completed must not regress the cache: keep
      // the draft (revision, questions) of the cached form if it is newer.
      const cached = queryClient.getQueryData<Form>(formKeys.detail(id!));
      if (cached && cached.draft_revision > fetched.draft_revision) {
        return {
          ...fetched,
          draft_revision: cached.draft_revision,
          questions: cached.questions,
          has_unpublished_changes: cached.has_unpublished_changes,
        };
      }
      return fetched;
    },
    enabled: !!id,
    refetchOnWindowFocus: false,
  });
};

const setFormCache = (queryClient: QueryClient, form: Form) => {
  queryClient.setQueryData(formKeys.detail(form.id), form);
};

const invalidateLists = (queryClient: QueryClient) =>
  queryClient.invalidateQueries({ queryKey: formKeys.lists() });

const invalidateTrashbin = (queryClient: QueryClient) =>
  queryClient.invalidateQueries({ queryKey: formKeys.trashbin() });

/**
 * Draft writes run one after the other (react-query mutation scope), so each one reads the
 * revision returned by the previous one instead of racing into a 412.
 */
const DRAFT_SCOPE = { id: "form-draft-writes" };

const cachedRevision = (queryClient: QueryClient, id: string) => {
  const form = queryClient.getQueryData<Form>(formKeys.detail(id));
  if (!form) {
    throw new Error(`Form ${id} is not loaded: no draft revision to send.`);
  }
  return form.draft_revision;
};

export const useMutationCreateForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (title?: string) => api.createForm(title),
    onSuccess: (form) => {
      setFormCache(queryClient, form);
      invalidateLists(queryClient);
    },
  });
};

/**
 * PATCH title / description / settings / response_reach. Sends the cached `draft_revision` as
 * `If-Match` and stores the returned form (with its new revision) in the cache.
 * A conflict rejects with an APIError of code 412 (see `isDraftConflict`).
 */
export const useMutationUpdateForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({ id, ...patch }: { id: string } & FormPatch) =>
      api.patchForm(id, patch, cachedRevision(queryClient, id)),
    onSuccess: (form) => {
      setFormCache(queryClient, form);
      invalidateLists(queryClient);
    },
  });
};

export const useMutationDeleteForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteForm(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: formKeys.detail(id) });
      invalidateLists(queryClient);
      invalidateTrashbin(queryClient);
    },
  });
};

export const useMutationRestoreForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.restoreForm(id),
    onSuccess: () => {
      invalidateLists(queryClient);
      invalidateTrashbin(queryClient);
    },
  });
};

export const useMutationHardDeleteForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.hardDeleteForm(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: formKeys.detail(id) });
      invalidateLists(queryClient);
      invalidateTrashbin(queryClient);
    },
  });
};

export const useMutationDuplicateForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.duplicateForm(id),
    onSuccess: (form) => {
      setFormCache(queryClient, form);
      invalidateLists(queryClient);
    },
  });
};

export const useMutationFavoriteForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, favorite }: { id: string; favorite: boolean }) =>
      api.setFormFavorite(id, favorite),
    onSuccess: (form) => {
      queryClient.setQueryData<Form>(formKeys.detail(form.id), (old) =>
        old ? { ...old, is_favorite: form.is_favorite } : old,
      );
      invalidateLists(queryClient);
    },
  });
};

/** Freeze the draft in a new version; the returned form replaces the cached one. */
export const useMutationPublishForm = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: (id: string) => api.publishForm(id),
    onSuccess: (form) => {
      setFormCache(queryClient, form);
      invalidateLists(queryClient);
    },
  });
};

export const useMutationDiscardChanges = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: (id: string) => api.discardFormChanges(id),
    onSuccess: (form) => {
      setFormCache(queryClient, form);
      invalidateLists(queryClient);
    },
  });
};

/** Reset the respond link: the previous slug stops working. Only the slug is merged in the cache. */
export const useMutationRegenerateSlug = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.regenerateFormSlug(id),
    onSuccess: (form) => {
      queryClient.setQueryData<Form>(formKeys.detail(form.id), (old) =>
        old ? { ...old, slug: form.slug } : old,
      );
      invalidateLists(queryClient);
    },
  });
};

export const useMutationToggleAccepting = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({ id, accepting }: { id: string; accepting: boolean }) =>
      api.toggleFormAccepting(id, accepting),
    onSuccess: (form) => {
      // Only the live switches: the draft (and its revision) is not touched by this call.
      queryClient.setQueryData<Form>(formKeys.detail(form.id), (old) =>
        old
          ? {
              ...old,
              accepting_responses: form.accepting_responses,
              response_state: form.response_state,
              status: form.status,
            }
          : old,
      );
      invalidateLists(queryClient);
    },
  });
};

/** Apply a change to the questions of the cached form and adopt the new draft revision. */
const updateQuestionsCache = (
  queryClient: QueryClient,
  formId: string,
  draftRevision: number,
  update: (questions: Question[]) => Question[],
) => {
  queryClient.setQueryData<Form>(formKeys.detail(formId), (form) =>
    form
      ? withDraftRevision(
          { ...form, questions: update(form.questions) },
          draftRevision,
        )
      : form,
  );
};

const stripRevision = <T extends object>({
  draft_revision: _revision, // eslint-disable-line @typescript-eslint/no-unused-vars
  ...rest
}: WithDraftRevision<T>): T => rest as unknown as T;

/**
 * Question mutations. Each one sends the cached `draft_revision` as `If-Match` (a stale
 * revision rejects with a 412 APIError) and keeps `useForm`'s `questions` and `draft_revision`
 * in sync with the response.
 */
export const useMutationCreateQuestion = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({
      formId,
      ...data
    }: {
      formId: string;
      type: Question["type"];
      position?: number;
    } & QuestionInput) =>
      api.createQuestion(formId, data, cachedRevision(queryClient, formId)),
    onSuccess: (data, { formId }) =>
      updateQuestionsCache(queryClient, formId, data.draft_revision, (qs) =>
        upsertQuestion(qs, stripRevision(data)),
      ),
  });
};

export const useMutationUpdateQuestion = () => {
  const queryClient = useQueryClient();
  return useMutation({
    // The editor shows the error inline on the block.
    meta: { noGlobalError: true },
    scope: DRAFT_SCOPE,
    mutationFn: ({
      formId,
      questionId,
      ...data
    }: { formId: string; questionId: string } & QuestionInput) =>
      api.patchQuestion(
        formId,
        questionId,
        data,
        cachedRevision(queryClient, formId),
      ),
    onSuccess: (data, { formId }) =>
      updateQuestionsCache(queryClient, formId, data.draft_revision, (qs) =>
        upsertQuestion(qs, stripRevision(data)),
      ),
  });
};

export const useMutationDeleteQuestion = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({
      formId,
      questionId,
    }: {
      formId: string;
      questionId: string;
    }) =>
      api.deleteQuestion(
        formId,
        questionId,
        cachedRevision(queryClient, formId),
      ),
    onSuccess: (data, { formId, questionId }) =>
      updateQuestionsCache(queryClient, formId, data.draft_revision, (qs) =>
        removeQuestion(qs, questionId),
      ),
  });
};

export const useMutationDuplicateQuestion = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({
      formId,
      questionId,
    }: {
      formId: string;
      questionId: string;
    }) =>
      api.duplicateQuestion(
        formId,
        questionId,
        cachedRevision(queryClient, formId),
      ),
    onSuccess: (data, { formId }) =>
      updateQuestionsCache(queryClient, formId, data.draft_revision, (qs) =>
        upsertQuestion(qs, stripRevision(data)),
      ),
  });
};

/** `order` lists every question id of the form. The cache is reordered optimistically. */
export const useMutationReorderQuestions = () => {
  const queryClient = useQueryClient();
  return useMutation({
    scope: DRAFT_SCOPE,
    mutationFn: ({ formId, order }: { formId: string; order: string[] }) =>
      api.reorderQuestions(formId, order, cachedRevision(queryClient, formId)),
    onMutate: ({ formId, order }) => {
      const previous = queryClient.getQueryData<Form>(formKeys.detail(formId));
      queryClient.setQueryData<Form>(formKeys.detail(formId), (form) =>
        form
          ? { ...form, questions: reorderQuestions(form.questions, order) }
          : form,
      );
      return { previous };
    },
    onError: (_error, { formId }, context) => {
      if (context?.previous) {
        queryClient.setQueryData(formKeys.detail(formId), context.previous);
      }
    },
    onSuccess: (data, { formId, order }) =>
      updateQuestionsCache(queryClient, formId, data.draft_revision, (qs) =>
        reorderQuestions(qs, order),
      ),
  });
};

/** Responses of a form, newest first; `fetchNextPage` loads the following page. */
export const useResponses = (
  formId: string,
  filters: ResponseFilters = {},
  enabled = true,
) => {
  return useInfiniteQuery({
    queryKey: [...formKeys.responsesList(formId), filters],
    queryFn: ({ pageParam }) => api.getResponses(formId, pageParam, filters),
    initialPageParam: 1,
    getNextPageParam: (last, pages) =>
      last.next ? pages.length + 1 : undefined,
    enabled,
  });
};

export const flattenResponses = (
  data: InfiniteData<Paginated<ResponseRow>> | undefined,
): ResponseRow[] => data?.pages.flatMap((page) => page.results) ?? [];

export const useResponsesSummary = (formId: string, enabled = true) => {
  return useQuery({
    queryKey: formKeys.responsesSummary(formId),
    queryFn: () => api.getResponsesSummary(formId),
    enabled,
  });
};

export const useResponse = (formId: string, responseId: string | null) => {
  return useQuery({
    queryKey: formKeys.response(formId, responseId ?? ""),
    queryFn: () => api.getResponse(formId, responseId!),
    enabled: !!responseId,
  });
};

export const useMutationDeleteResponse = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      formId,
      responseId,
    }: {
      formId: string;
      responseId: string;
    }) => api.deleteResponse(formId, responseId),
    onSuccess: (_data, { formId }) => {
      // Not the whole `responses` key: the still open detail of the deleted response would
      // refetch and 404.
      queryClient.invalidateQueries({
        queryKey: formKeys.responsesList(formId),
      });
      queryClient.invalidateQueries({
        queryKey: formKeys.responsesSummary(formId),
      });
      // The counter of the form changed.
      queryClient.invalidateQueries({ queryKey: formKeys.detail(formId) });
      invalidateLists(queryClient);
    },
  });
};

/** Text answers of one question, newest first; `fetchNextPage` loads the following page. */
export const useQuestionTexts = (
  formId: string,
  questionId: string | null,
  search = "",
) => {
  return useInfiniteQuery({
    queryKey: formKeys.questionTexts(formId, questionId ?? "", search),
    queryFn: ({ pageParam }) =>
      api.getQuestionTexts(formId, questionId!, search, pageParam),
    initialPageParam: 1,
    getNextPageParam: (last, pages) =>
      last.next ? pages.length + 1 : undefined,
    enabled: !!questionId,
  });
};

export const useMutationDeleteAllResponses = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (formId: string) => api.deleteAllResponses(formId),
    onSuccess: (_data, formId) => {
      // Drop the open detail too: every response is gone.
      queryClient.removeQueries({
        queryKey: [...formKeys.responses(formId), "detail"],
      });
      queryClient.invalidateQueries({ queryKey: formKeys.responses(formId) });
      queryClient.invalidateQueries({ queryKey: formKeys.detail(formId) });
      invalidateLists(queryClient);
    },
  });
};

/** Fetch the export and save it through a temporary object URL. */
export const useMutationExportResponses = () => {
  return useMutation({
    mutationFn: async ({
      formId,
      format,
    }: {
      formId: string;
      format: ExportFormat;
    }) => {
      const result = await api.exportResponses(formId, format);
      if ("queued" in result) {
        return { queued: true };
      }
      const { blob, filename } = result;
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      return { queued: false };
    },
  });
};
