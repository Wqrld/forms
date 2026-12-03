import { tokens } from "@/styles/cunningham-tokens";

export type ThemeName = keyof typeof tokens.themes;

/**
 * The La Suite theme is the default. DSFR/ANCT themes are reserved for French
 * State services and only used when an operator sets FRONTEND_THEME.
 */
export const DEFAULT_THEME: ThemeName = "default";

export const isThemeName = (theme: unknown): theme is ThemeName =>
  typeof theme === "string" && Object.hasOwn(tokens.themes, theme);

/**
 * Returns the theme to apply for the configured FRONTEND_THEME, falling back
 * to the default theme when it is unset or unknown.
 */
export const resolveTheme = (frontendTheme?: string | null): ThemeName =>
  isThemeName(frontendTheme) ? frontendTheme : DEFAULT_THEME;
