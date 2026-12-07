import { MainLayout } from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { redirect } from "@/features/api/fetchApi";
import { useAuth } from "@/features/auth/Auth";
import { NewFormButton } from "@/features/forms-explorer/components/NewFormButton";
import {
  ExplorerScope,
  useExplorerScope,
} from "@/features/forms-explorer/hooks/useExplorerScope";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";
import { GlobalLayout } from "../global/GlobalLayout";
import { HeaderIcon, HeaderRight } from "../header/Header";
import { LeftPanelMobile } from "../left-panel/LeftPanelMobile";
import { useSyncUserLanguage } from "../../hooks/useSyncUserLanguage";

export const getExplorerLayout = (page: React.ReactElement) => {
  return (
    <GlobalLayout>
      <ExplorerLayout>{page}</ExplorerLayout>
    </GlobalLayout>
  );
};

const NAV_ITEMS: { scope: ExplorerScope; icon: string }[] = [
  { scope: "mine", icon: "description" },
  { scope: "shared", icon: "group" },
  { scope: "recent", icon: "schedule" },
  { scope: "favorites", icon: "star_border" },
  { scope: "trash", icon: "delete" },
];

/**
 * Authenticated shell of the form lists: header + left panel navigation.
 * Anonymous visitors are sent to the 401 page, which offers to log in.
 */
export const ExplorerLayout = ({ children }: { children: React.ReactNode }) => {
  const { t } = useTranslation();
  const { pathname } = useRouter();
  const currentScope = useExplorerScope();
  const { user } = useAuth();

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
      icon={<HeaderIcon />}
      rightHeaderContent={<HeaderRight />}
      leftPanelContent={
        <>
          <div className="forms__explorer-nav__actions">
            <NewFormButton fullWidth />
          </div>
          <nav className="forms__explorer-nav" aria-label={t("explorer.nav")}>
            {NAV_ITEMS.map((item) => {
              const active =
                pathname === "/forms" && currentScope === item.scope;
              return (
                <Link
                  key={item.scope}
                  href={
                    item.scope === "mine"
                      ? "/forms"
                      : `/forms?scope=${item.scope}`
                  }
                  className={clsx("forms__explorer-nav__item", {
                    "forms__explorer-nav__item--active": active,
                  })}
                  aria-current={active ? "page" : undefined}
                >
                  <span className="material-icons" aria-hidden="true">
                    {item.icon}
                  </span>
                  {t(`explorer.scope.${item.scope}`)}
                </Link>
              );
            })}
          </nav>
          <LeftPanelMobile />
        </>
      }
    >
      {children}
    </MainLayout>
  );
};
