import type { ReactElement, ReactNode } from "react";
import type { NextPage } from "next";
import type { AppProps } from "next/app";
import Head from "next/head";
import { useTranslation } from "react-i18next";
import { CunninghamProvider } from "@gouvfr-lasuite/ui-components";

import "@/styles/globals.scss";
import "@/features/i18n/initI18n";
import { QueryProvider } from "@/features/api/QueryProvider";
import { ConfigProvider } from "@/features/config/ConfigProvider";
import { capitalizeRegion } from "@/features/i18n/utils";
import {
  removeQuotes,
  ThemeProvider,
  useTheme,
  useThemeTokens,
} from "@/features/ui/theme/ThemeContext";

export type NextPageWithLayout<P = object, IP = P> = NextPage<P, IP> & {
  getLayout?: (page: ReactElement) => ReactNode;
};

type AppPropsWithLayout = AppProps & {
  Component: NextPageWithLayout;
};

export default function App(props: AppPropsWithLayout) {
  return (
    <ThemeProvider>
      <AppInner {...props} />
    </ThemeProvider>
  );
}

const AppInner = ({ Component, pageProps }: AppPropsWithLayout) => {
  // Use the layout defined at the page level, if available
  const getLayout = Component.getLayout ?? ((page) => page);
  const { t, i18n } = useTranslation();
  const { theme } = useTheme();
  const themeTokens = useThemeTokens();

  return (
    <>
      <Head>
        <title>{t("app_title")}</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link
          rel="icon"
          href={removeQuotes(themeTokens.components.favicon.src)}
          type="image/svg+xml"
        />
      </Head>
      <CunninghamProvider
        currentLocale={capitalizeRegion(i18n.language)}
        theme={theme}
      >
        <QueryProvider>
          <ConfigProvider>
            {getLayout(<Component {...pageProps} />)}
          </ConfigProvider>
        </QueryProvider>
      </CunninghamProvider>
    </>
  );
};
