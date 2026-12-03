import { useEffect } from "react";
import { SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL } from "@/features/api/fetchApi";
import { useAuth } from "./Auth";

/**
 * Sends a logged-in user to the page they tried to reach before logging in,
 * or to their forms otherwise.
 */
export const useRedirectAfterLogin = () => {
  const { user } = useAuth();

  useEffect(() => {
    if (!user) {
      return;
    }
    const attemptedUrl = sessionStorage.getItem(
      SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL,
    );
    sessionStorage.removeItem(SESSION_STORAGE_REDIRECT_AFTER_LOGIN_URL);
    window.location.href = attemptedUrl ?? "/forms";
  }, [user]);
};
