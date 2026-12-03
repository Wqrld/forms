import { Button } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { getSimpleLayout } from "@/features/layouts/components/simple/SimpleLayout";
import { GenericDisclaimer } from "@/features/ui/components/generic-disclaimer/GenericDisclaimer";

export default function ForbiddenPage() {
  const { t } = useTranslation();
  return (
    <GenericDisclaimer message={t("403.title")} icon="block">
      <Button
        href="/"
        icon={<span className="material-icons">home</span>}
      >
        {t("403.button")}
      </Button>
    </GenericDisclaimer>
  );
}

ForbiddenPage.getLayout = getSimpleLayout;
