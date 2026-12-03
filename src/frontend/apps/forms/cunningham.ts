import { cunninghamConfig } from "@gouvfr-lasuite/ui-components";
import deepMerge from "deepmerge";

type ThemeName = keyof typeof cunninghamConfig.themes;

/**
 * La Gaufre (app switcher) source per theme family. State themes (DSFR/ANCT)
 * are only selected at runtime through FRONTEND_THEME by French State
 * deployments; they keep the service lists Drive uses.
 */
const GAUFRE_WIDGET = "https://static.suite.anct.gouv.fr/widgets/lagaufre.js";
const gaufreApiUrl = (theme: string) =>
  theme.startsWith("anct")
    ? "https://operateurs.suite.anct.gouv.fr/api/v1.0/lagaufre/services/?operator=9f5624fc-ef99-4d10-ae3f-403a81eb16ef&siret=21870030000013"
    : "https://lasuite.numerique.gouv.fr/api/services";

const getComponents = (theme: string) => ({
  gaufre: {
    widgetPath: `'${GAUFRE_WIDGET}'`,
    apiUrl: `'${gaufreApiUrl(theme)}'`,
  },
  favicon: {
    src: "'/assets/favicon.svg'",
  },
});

/**
 * The La Suite themes (`default`, `dark`) use Hanken Grotesk, which we self-host
 * through @fontsource-variable (registered as "Hanken Grotesk Variable").
 */
const HANKEN_FAMILIES = {
  base: "Hanken Grotesk Variable, Hanken Grotesk, Inter, Roboto Flex Variable, sans-serif",
  accent:
    "Hanken Grotesk Variable, Hanken Grotesk, Inter, Roboto Flex Variable, sans-serif",
};
const LA_SUITE_THEMES = ["default", "dark"];

const themes = Object.fromEntries(
  (Object.keys(cunninghamConfig.themes) as ThemeName[]).map((theme) => [
    theme,
    {
      ...(LA_SUITE_THEMES.includes(theme) && {
        globals: { font: { families: HANKEN_FAMILIES } },
      }),
      components: getComponents(theme),
    },
  ]),
);

const config = deepMerge(cunninghamConfig, { themes });

export default config;
