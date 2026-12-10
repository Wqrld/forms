import { useTranslation } from "react-i18next";
import { NewFormButton } from "./NewFormButton";

export const FormsExplorerEmpty = ({
  showCreate,
}: {
  showCreate?: boolean;
}) => {
  const { t } = useTranslation();
  return (
    <div className="forms__explorer-empty">
      <span className="material-icons" aria-hidden="true">
        inventory_2
      </span>
      <strong>{t("explorer.empty.title")}</strong>
      <span>{t("explorer.empty.description")}</span>
      {showCreate && <NewFormButton />}
    </div>
  );
};
