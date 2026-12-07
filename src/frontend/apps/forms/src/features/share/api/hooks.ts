import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { formKeys } from "@/features/forms/api/hooks";
import { Form, FormRole, LinkReach } from "@/features/forms/api/types";
import * as api from "./shareApi";
import { USER_SEARCH_MIN_LENGTH } from "./types";

export const shareKeys = {
  all: (formId: string) => ["forms", "share", formId] as const,
  accesses: (formId: string) => [...shareKeys.all(formId), "accesses"] as const,
  invitations: (formId: string) =>
    [...shareKeys.all(formId), "invitations"] as const,
  usersAll: (formId: string) => [...shareKeys.all(formId), "users"] as const,
  users: (formId: string, q: string) =>
    [...shareKeys.usersAll(formId), q] as const,
};

export const useFormAccesses = (formId: string, enabled = true) =>
  useQuery({
    queryKey: shareKeys.accesses(formId),
    queryFn: () => api.getAccesses(formId),
    enabled,
  });

export const useFormInvitations = (formId: string, enabled = true) =>
  useInfiniteQuery({
    queryKey: shareKeys.invitations(formId),
    queryFn: ({ pageParam }) => api.getInvitations(formId, pageParam),
    initialPageParam: 1,
    getNextPageParam: (last, pages) =>
      last.next ? pages.length + 1 : undefined,
    enabled,
  });

/** User search, only run for queries long enough for the backend to answer. */
export const useUserSearch = (q: string, formId: string, enabled = true) =>
  useQuery({
    queryKey: shareKeys.users(formId, q),
    queryFn: () => api.searchUsers(q, formId),
    enabled: enabled && q.length >= USER_SEARCH_MIN_LENGTH,
    placeholderData: (previous) => previous,
    meta: { noGlobalError: true },
  });

/** Errors of these mutations are shown by the share modal, not by the global toast. */
const META = { noGlobalError: true };

const useInvalidate = (formId: string) => {
  const queryClient = useQueryClient();
  return {
    accesses: () =>
      queryClient.invalidateQueries({ queryKey: shareKeys.accesses(formId) }),
    invitations: () =>
      queryClient.invalidateQueries({
        queryKey: shareKeys.invitations(formId),
      }),
    users: () =>
      queryClient.invalidateQueries({ queryKey: shareKeys.usersAll(formId) }),
  };
};

export const useMutationCreateAccess = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: ({ userId, role }: { userId: string; role: FormRole }) =>
      api.createAccess(formId, userId, role),
    onSuccess: () => {
      invalidate.accesses();
      invalidate.users();
    },
  });
};

export const useMutationUpdateAccess = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: ({ accessId, role }: { accessId: string; role: FormRole }) =>
      api.updateAccess(formId, accessId, role),
    onSuccess: invalidate.accesses,
  });
};

export const useMutationDeleteAccess = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: (accessId: string) => api.deleteAccess(formId, accessId),
    onSuccess: () => {
      invalidate.accesses();
      invalidate.users();
    },
  });
};

export const useMutationCreateInvitation = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: ({ email, role }: { email: string; role: FormRole }) =>
      api.createInvitation(formId, email, role),
    onSuccess: invalidate.invitations,
  });
};

export const useMutationUpdateInvitation = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: ({
      invitationId,
      role,
    }: {
      invitationId: string;
      role: FormRole;
    }) => api.updateInvitation(formId, invitationId, role),
    onSuccess: invalidate.invitations,
  });
};

export const useMutationDeleteInvitation = (formId: string) => {
  const invalidate = useInvalidate(formId);
  return useMutation({
    meta: META,
    mutationFn: (invitationId: string) =>
      api.deleteInvitation(formId, invitationId),
    onSuccess: invalidate.invitations,
  });
};

/** Update the edit link of the form, and merge the result in the form caches. */
export const useMutationUpdateLinkConfiguration = (formId: string) => {
  const queryClient = useQueryClient();
  return useMutation({
    meta: META,
    mutationFn: ({
      linkReach,
      linkRole,
    }: {
      linkReach: LinkReach;
      linkRole?: FormRole;
    }) => api.updateLinkConfiguration(formId, linkReach, linkRole),
    onSuccess: (link) => {
      queryClient.setQueryData<Form>(formKeys.detail(formId), (old) =>
        old
          ? { ...old, link_reach: link.link_reach, link_role: link.link_role }
          : old,
      );
      queryClient.invalidateQueries({ queryKey: formKeys.lists() });
    },
  });
};
