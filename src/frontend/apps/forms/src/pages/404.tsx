import { Button } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { getSimpleLayout } from "@/features/layouts/components/simple/SimpleLayout";
import { GenericDisclaimer } from "@/features/ui/components/generic-disclaimer/GenericDisclaimer";

export default function NotFoundPage() {
  const { t } = useTranslation();
  return (
    <GenericDisclaimer message={t("404.title")} icon="search_off">
      <Button
        href="/"
        icon={<span className="material-icons">home</span>}
      >
        {t("404.button")}
      </Button>
    </GenericDisclaimer>
  );
}

NotFoundPage.getLayout = getSimpleLayout;
