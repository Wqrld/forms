import { createContext, PropsWithChildren, useContext, useState } from "react";
import { DEFAULT_THEME, ThemeName } from "@/features/config/theme";
import { tokens } from "@/styles/cunningham-tokens";

interface ThemeContextType {
  theme: ThemeName;
  setTheme: (theme: ThemeName) => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

/**
 * Holds the active Cunningham theme. ConfigProvider sets it from FRONTEND_THEME.
 */
export const ThemeProvider = ({ children }: PropsWithChildren) => {
  const [theme, setTheme] = useState<ThemeName>(DEFAULT_THEME);
  return (
    <ThemeContext.Provider value={{ theme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return context;
};

/**
 * Tokens of the active theme, e.g. to read component tokens (favicon, gaufre).
 */
export const useThemeTokens = () => {
  const { theme } = useTheme();
  return tokens.themes[theme] as (typeof tokens.themes)[typeof DEFAULT_THEME];
};

// Cunningham keeps the quotes of string tokens, strip them before use.
export const removeQuotes = (str: string) => str.replace(/^['"]|['"]$/g, "");
