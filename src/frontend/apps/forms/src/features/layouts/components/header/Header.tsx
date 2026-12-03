import Link from "next/link";
import { useResponsive } from "@gouvfr-lasuite/ui-components";
import { Logo } from "@/features/ui/components/logo/Logo";
import { Gaufre } from "@/features/ui/components/gaufre/Gaufre";
import { UserProfile } from "@/features/ui/components/user/UserProfile";
import { LanguagePickerHeader } from "./LanguagePickerHeader";

export const HeaderIcon = () => {
  return (
    <Link href="/" className="forms__header__left">
      <Logo />
    </Link>
  );
};

/**
 * On tablet and mobile these items move to the left panel (LeftPanelMobile).
 */
export const HeaderRight = () => {
  const { isTablet } = useResponsive();

  if (isTablet) {
    return null;
  }

  return (
    <>
      <LanguagePickerHeader />
      <Gaufre />
      <UserProfile />
    </>
  );
};
