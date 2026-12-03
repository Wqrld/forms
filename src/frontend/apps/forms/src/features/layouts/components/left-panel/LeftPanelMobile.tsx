import { useResponsive } from "@gouvfr-lasuite/ui-components";
import { Gaufre } from "@/features/ui/components/gaufre/Gaufre";
import { UserProfile } from "@/features/ui/components/user/UserProfile";
import { LanguagePickerHeader } from "../header/LanguagePickerHeader";

/**
 * Header items shown at the bottom of the left panel on tablet and mobile.
 */
export const LeftPanelMobile = () => {
  const { isTablet } = useResponsive();

  if (!isTablet) {
    return null;
  }

  return (
    <div className="forms__left-panel-mobile">
      <LanguagePickerHeader />
      <Gaufre />
      <UserProfile />
    </div>
  );
};
