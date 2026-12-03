import { LaGaufreV2 } from "@gouvfr-lasuite/ui-components";
import { useConfig } from "@/features/config/ConfigProvider";
import {
  removeQuotes,
  useTheme,
  useThemeTokens,
} from "@/features/ui/theme/ThemeContext";

export const Gaufre = () => {
  const { config } = useConfig();
  const { theme } = useTheme();
  const { gaufre } = useThemeTokens().components;

  if (config.FRONTEND_HIDE_GAUFRE) {
    return null;
  }

  return (
    <LaGaufreV2
      widgetPath={removeQuotes(gaufre.widgetPath)}
      apiUrl={removeQuotes(gaufre.apiUrl)}
      showMoreLimit={theme.startsWith("anct") ? 100 : 6}
    />
  );
};
