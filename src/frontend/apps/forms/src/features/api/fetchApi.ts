import { baseApiUrl, isJson } from "./utils";
import { APIError } from "./APIError";

/**
 * Retrieves the CSRF token from the document's cookies.
 */
function getCSRFToken() {
  return document.cookie
    .split(";")
    .filter((cookie) => cookie.trim().startsWith("csrftoken="))
    .map((cookie) => cookie.split("=")[1])
    .pop();
}

export const SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL =
  "redirect_after_login_url";

export const redirect = (url: string, saveRedirectAfterLoginUrl = true) => {
  if (saveRedirectAfterLoginUrl) {
    sessionStorage.setItem(
      SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL,
      window.location.href,
    );
  }
  window.location.href = url;
};

export interface fetchAPIOptions {
  redirectOn40x?: boolean;
}

export const fetchAPI = async (
  input: string,
  init?: RequestInit & { params?: Record<string, string | number | boolean> },
  options?: fetchAPIOptions,
) => {
  const { params, ...requestInit } = init ?? {};
  const apiUrl = new URL(`${baseApiUrl("1.0")}${input}`);
  Object.entries(params ?? {}).forEach(([key, value]) => {
    apiUrl.searchParams.set(key, String(value));
  });
  const csrfToken = getCSRFToken();

  const response = await fetch(apiUrl, {
    ...requestInit,
    credentials: "include",
    headers: {
      ...requestInit.headers,
      "Content-Type": "application/json",
      ...(csrfToken && { "X-CSRFToken": csrfToken }),
    },
  });

  const redirectOn40x = options?.redirectOn40x ?? true;
  if (response.status === 401 && redirectOn40x) {
    redirect("/401");
    // So that the app can handle the error and not show a toast by verifying the error code.
    throw new APIError(response.status);
  }

  if (response.status === 403 && redirectOn40x) {
    // Don't save the attempted url: going back to it after login would loop.
    redirect("/403", false);
    throw new APIError(response.status);
  }

  if (response.ok) {
    return response;
  }

  const data = await response.text();

  if (isJson(data)) {
    throw new APIError(response.status, JSON.parse(data));
  }

  throw new APIError(response.status);
};
