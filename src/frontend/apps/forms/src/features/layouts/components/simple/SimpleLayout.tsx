import { MainLayout } from "@gouvfr-lasuite/ui-components";
import { GlobalLayout } from "../global/GlobalLayout";
import { HeaderIcon, HeaderRight } from "../header/Header";
import { LeftPanelMobile } from "../left-panel/LeftPanelMobile";

export const getSimpleLayout = (page: React.ReactElement) => {
  return <SimpleLayout>{page}</SimpleLayout>;
};

/**
 * Header only, no left panel on desktop: home and error pages.
 */
export const SimpleLayout = ({ children }: { children: React.ReactNode }) => {
  return (
    <GlobalLayout>
      <MainLayout
        enableResize
        hideLeftPanelOnDesktop
        leftPanelContent={<LeftPanelMobile />}
        icon={<HeaderIcon />}
        rightHeaderContent={<HeaderRight />}
      >
        {children}
      </MainLayout>
    </GlobalLayout>
  );
};
