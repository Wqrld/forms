import { fetchAPI } from "@/features/api/fetchApi";
import { NotificationSubscription, UnsubscribeInfo } from "./types";

export const getSubscription = async (
  formId: string,
): Promise<NotificationSubscription> => {
  const response = await fetchAPI(`forms/${formId}/notifications/me/`);
  return response.json();
};

export const putSubscription = async (
  formId: string,
  body: NotificationSubscription,
): Promise<NotificationSubscription> => {
  const response = await fetchAPI(`forms/${formId}/notifications/me/`, {
    method: "PUT",
    body: JSON.stringify(body),
  });
  return response.json();
};

// The unsubscribe page is public (the signed token is the credential): no 401/403 redirect.
const options = { redirectOn40x: false };

export const getUnsubscribeInfo = async (
  token: string,
): Promise<UnsubscribeInfo> => {
  const response = await fetchAPI(
    "notifications/unsubscribe/",
    { params: { t: token } },
    options,
  );
  return response.json();
};

export const unsubscribe = async (token: string): Promise<UnsubscribeInfo> => {
  const response = await fetchAPI(
    "notifications/unsubscribe/",
    { method: "POST", params: { t: token } },
    options,
  );
  return response.json();
};
