import { cunninghamConfig } from "@gouvfr-lasuite/ui-components";
import deepMerge from "deepmerge";

type ThemeName = keyof typeof cunninghamConfig.themes;

const getComponents = () => ({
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
      components: getComponents(),
    },
  ]),
);

const config = deepMerge(cunninghamConfig, { themes });

export default config;
