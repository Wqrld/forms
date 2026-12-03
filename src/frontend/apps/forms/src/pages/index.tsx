import { Button, Hero, HomeGutter } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { login, useAuth } from "@/features/auth/Auth";
import { useRedirectAfterLogin } from "@/features/auth/useRedirectAfterLogin";
import { useConfig } from "@/features/config/ConfigProvider";
import { getSimpleLayout } from "@/features/layouts/components/simple/SimpleLayout";
import { Logo } from "@/features/ui/components/logo/Logo";

/**
 * Public home page. Logged-in users are sent to their forms.
 */
export default function HomePage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { config } = useConfig();

  useRedirectAfterLogin();

  if (user) {
    return null;
  }

  return (
    <HomeGutter>
      <Hero
        logo={<Logo />}
        banner="/assets/home-banner.svg"
        title={t("home.title")}
        subtitle={t("home.subtitle")}
        mainButton={
          <div className="forms__home__buttons">
            <Button onClick={() => login()}>{t("home.main_button")}</Button>
            {config.FRONTEND_MORE_LINK && (
              <Button
                variant="bordered"
                href={config.FRONTEND_MORE_LINK}
                target="_blank"
              >
                {t("home.more")}
              </Button>
            )}
          </div>
        }
      />
    </HomeGutter>
  );
}

HomePage.getLayout = getSimpleLayout;
