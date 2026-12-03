import { Button } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { login } from "@/features/auth/Auth";
import { getSimpleLayout } from "@/features/layouts/components/simple/SimpleLayout";
import { GenericDisclaimer } from "@/features/ui/components/generic-disclaimer/GenericDisclaimer";

export default function UnauthorizedPage() {
  const { t } = useTranslation();
  return (
    <GenericDisclaimer message={t("401.title")} icon="lock">
      <Button
        onClick={() => {
          // Come back to the home page after login, to avoid a redirect loop
          // on /401. The home page then sends the user to the attempted url.
          login(new URL("/", window.location.origin).toString());
        }}
      >
        {t("401.button")}
      </Button>
    </GenericDisclaimer>
  );
}

UnauthorizedPage.getLayout = getSimpleLayout;
