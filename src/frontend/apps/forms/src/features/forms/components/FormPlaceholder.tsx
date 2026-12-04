import { useTranslation } from "react-i18next";

/** Stand-in for the editor / responses table / settings, which land in later chunks. */
export const FormPlaceholder = () => {
  const { t } = useTranslation();
  return <div className="forms__form-placeholder">{t("form.coming_next")}</div>;
};
