import { LaGaufreV2 } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { useConfig } from "@/features/config/ConfigProvider";

/**
 * App switcher (La Gaufre), configured like Docs through the `waffle` key of the theme
 * customization file. Nothing is rendered (and nothing third-party is loaded) unless the
 * operator provides `apiUrl` or static `data.services`.
 */
export const Gaufre = () => {
  const { t } = useTranslation();
  const { config } = useConfig();
  const waffle = config.theme_customization?.waffle;

  if (config.FRONTEND_HIDE_GAUFRE || (!waffle?.apiUrl && !waffle?.data)) {
    return null;
  }

  return (
    <LaGaufreV2
      {...waffle}
      label={waffle.label ?? t("gaufre.label")}
      newWindowLabelSuffix={` (${t("gaufre.new_window")})`}
    />
  );
};
