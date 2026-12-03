import Head from "next/head";
import Script from "next/script";
import { createContext, useContext, useEffect } from "react";
import { useTheme } from "@/features/ui/theme/ThemeContext";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";
import { useApiConfig } from "./useApiConfig";
import { ApiConfig } from "./types";
import { resolveTheme } from "./theme";

export interface ConfigContextType {
  config: ApiConfig;
}

export const ConfigContext = createContext<ConfigContextType | undefined>(
  undefined,
);

export const useConfig = () => {
  const context = useContext(ConfigContext);
  if (!context) {
    throw new Error("useConfig must be used within a ConfigProvider");
  }
  return context;
};

export const ConfigProvider = ({ children }: { children: React.ReactNode }) => {
  const { data: config } = useApiConfig();
  const { setTheme } = useTheme();

  useEffect(() => {
    setTheme(resolveTheme(config?.FRONTEND_THEME));
  }, [config?.FRONTEND_THEME, setTheme]);

  if (!config) {
    return <SpinnerPage />;
  }

  return (
    <ConfigContext.Provider value={{ config }}>
      {config.FRONTEND_CSS_URL && (
        <Head>
          <link rel="stylesheet" href={config.FRONTEND_CSS_URL} />
        </Head>
      )}
      {config.FRONTEND_JS_URL && <Script src={config.FRONTEND_JS_URL} />}
      {children}
    </ConfigContext.Provider>
  );
};
