import { MainLayout } from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { redirect } from "@/features/api/fetchApi";
import { useAuth } from "@/features/auth/Auth";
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

const NAV_ITEMS = [
  { href: "/forms", icon: "description", label: "explorer.my_forms" },
];

/**
 * Authenticated shell of the form lists: header + left panel navigation.
 * Anonymous visitors are sent to the 401 page, which offers to log in.
 */
export const ExplorerLayout = ({ children }: { children: React.ReactNode }) => {
  const { t } = useTranslation();
  const { pathname } = useRouter();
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
          <nav className="forms__explorer-nav">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={clsx("forms__explorer-nav__item", {
                  "forms__explorer-nav__item--active": pathname === item.href,
                })}
                aria-current={pathname === item.href ? "page" : undefined}
              >
                <span className="material-icons" aria-hidden="true">
                  {item.icon}
                </span>
                {t(item.label)}
              </Link>
            ))}
          </nav>
          <LeftPanelMobile />
        </>
      }
    >
      {children}
    </MainLayout>
  );
};
