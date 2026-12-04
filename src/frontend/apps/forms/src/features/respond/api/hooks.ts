import { useMutation, useQuery } from "@tanstack/react-query";
import { getPublicForm, submitResponse } from "./respondApi";
import { ResponseSubmit } from "./types";

export const publicFormKey = (slug: string) => ["public-form", slug] as const;

/** Errors are handled by the page (404, closed…): no global toast. */
export const usePublicForm = (slug: string | undefined) =>
  useQuery({
    queryKey: publicFormKey(slug ?? ""),
    queryFn: () => getPublicForm(slug!),
    enabled: !!slug,
    meta: { noGlobalError: true },
    refetchOnWindowFocus: false,
  });

export const useMutationSubmitResponse = (slug: string) =>
  useMutation({
    mutationFn: (body: ResponseSubmit) => submitResponse(slug, body),
    meta: { noGlobalError: true },
  });
