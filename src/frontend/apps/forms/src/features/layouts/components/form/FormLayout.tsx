import { MainLayout } from "@gouvfr-lasuite/ui-components";
import { useRouter } from "next/router";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { redirect } from "@/features/api/fetchApi";
import { useAuth } from "@/features/auth/Auth";
import { FormTopBar } from "@/features/forms/components/FormTopBar";
import { useForm } from "@/features/forms/api/hooks";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";
import { GlobalLayout } from "../global/GlobalLayout";
import { HeaderIcon, HeaderRight } from "../header/Header";
import { LeftPanelMobile } from "../left-panel/LeftPanelMobile";
import { useSyncUserLanguage } from "../../hooks/useSyncUserLanguage";

export const getFormLayout = (page: React.ReactElement) => {
  return (
    <GlobalLayout>
      <FormLayout>{page}</FormLayout>
    </GlobalLayout>
  );
};

/**
 * Shell of the per-form pages (`/forms/[id]/edit|responses|settings`): header, then the form
 * top bar (back link, title, tabs, publish) above the page. The `[id]` is read client-side
 * because the pages are statically exported.
 */
export const FormLayout = ({ children }: { children: React.ReactNode }) => {
  const { t } = useTranslation();
  const router = useRouter();
  const { user } = useAuth();
  const id = typeof router.query.id === "string" ? router.query.id : undefined;
  const { data: form, isError } = useForm(user ? id : undefined);

  useSyncUserLanguage();

  useEffect(() => {
    if (user === null) {
      redirect("/401");
    }
  }, [user]);

  if (!user) {
    return <SpinnerPage />;
  }

  return (
    <MainLayout
      enableResize
      hideLeftPanelOnDesktop
      icon={<HeaderIcon />}
      rightHeaderContent={<HeaderRight />}
      leftPanelContent={<LeftPanelMobile />}
    >
      <div className="forms__form-layout">
        {form ? <FormTopBar form={form} /> : null}
        {form ? (
          children
        ) : isError ? (
          <div className="forms__responses__empty" role="alert">
            <p className="forms__responses__empty-title">
              {t("respond.not_found")}
            </p>
          </div>
        ) : (
          <SpinnerPage />
        )}
      </div>
    </MainLayout>
  );
};
