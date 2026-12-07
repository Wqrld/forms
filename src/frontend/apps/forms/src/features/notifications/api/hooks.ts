import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as api from "./notificationsApi";
import { NotificationSubscription } from "./types";

export const notificationKeys = {
  subscription: (formId: string) => ["forms", "notifications", formId] as const,
};

export const useSubscription = (formId: string, enabled = true) =>
  useQuery({
    queryKey: notificationKeys.subscription(formId),
    queryFn: () => api.getSubscription(formId),
    enabled,
  });

export const useMutationSetSubscription = (formId: string) => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: NotificationSubscription) =>
      api.putSubscription(formId, body),
    // Optimistic: the radios and the switch are controlled by the cached subscription.
    onMutate: async (body) => {
      const key = notificationKeys.subscription(formId);
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<NotificationSubscription>(key);
      queryClient.setQueryData(key, body);
      return { previous };
    },
    onError: (_error, _body, context) =>
      queryClient.setQueryData(
        notificationKeys.subscription(formId),
        context?.previous,
      ),
    onSuccess: (data) =>
      queryClient.setQueryData(notificationKeys.subscription(formId), data),
  });
};

export const useUnsubscribeInfo = (token: string | undefined) =>
  useQuery({
    queryKey: ["notifications", "unsubscribe", token],
    queryFn: () => api.getUnsubscribeInfo(token!),
    enabled: !!token,
    retry: false,
    meta: { noGlobalError: true },
    refetchOnWindowFocus: false,
  });

export const useMutationUnsubscribe = (token: string) =>
  useMutation({
    mutationFn: () => api.unsubscribe(token),
    meta: { noGlobalError: true },
  });
