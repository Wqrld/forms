import { LanguagePicker } from "@gouvfr-lasuite/ui-components";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "@/features/auth/Auth";
import { getDriver } from "@/features/config/Config";
import { LANGUAGES } from "@/features/i18n/conf";
import { findLanguage } from "@/features/i18n/utils";

/**
 * Switches the interface language and saves it to the user profile when
 * logged in (Django expects lowercase codes like "en-us").
 */
export const LanguagePickerHeader = () => {
  const { i18n } = useTranslation();
  const { user, refreshUser } = useAuth();

  const languages = useMemo(() => {
    const current = findLanguage(i18n.language);
    return LANGUAGES.map((language) => ({
      ...language,
      isChecked: language.value === current?.value,
    }));
  }, [i18n.language]);

  const onChange = (value: string) => {
    i18n.changeLanguage(value).catch((err) => {
      console.error("Error changing language", err);
    });
    if (user) {
      void getDriver()
        .updateUser({ id: user.id, language: value })
        .then(() => refreshUser?.());
    }
  };

  return (
    <LanguagePicker
      languages={languages}
      onChange={onChange}
      size="small"
      color="neutral"
      compact
    />
  );
};
