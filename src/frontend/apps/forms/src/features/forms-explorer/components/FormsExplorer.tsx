import { useTranslation } from "react-i18next";
import { FormsExplorerEmpty } from "./FormsExplorerEmpty";

/**
 * Form list of the current user. Lists land with the forms API (Milestone 1).
 */
export const FormsExplorer = () => {
  const { t } = useTranslation();
  return (
    <div className="forms__explorer">
      <h1 className="forms__explorer__title">{t("explorer.my_forms")}</h1>
      <div className="forms__explorer__card">
        <FormsExplorerEmpty />
      </div>
    </div>
  );
};
