import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "@/features/auth/Auth";
import { getDriver } from "@/features/config/Config";
import { findLanguage } from "@/features/i18n/utils";

/**
 * Keeps the interface language and the user's profile language in sync:
 * a new user (language null) gets the detected language saved, otherwise the
 * saved language is applied once the user is loaded.
 */
export const useSyncUserLanguage = () => {
  const { user, refreshUser } = useAuth();
  const { i18n } = useTranslation();

  // Frontend -> Backend, so that emails use the right language.
  useEffect(() => {
    if (!user || user.language) {
      return;
    }
    const language = findLanguage(i18n.language);
    if (!language) {
      return;
    }
    void getDriver()
      .updateUser({ id: user.id, language: language.value })
      .then(() => refreshUser?.());
  }, [user, i18n.language]);

  // Backend -> Frontend, once per loaded user.
  useEffect(() => {
    if (user?.language) {
      i18n.changeLanguage(user.language).catch((err) => {
        console.error("Error changing language", err);
      });
    }
  }, [user?.id]);
};
