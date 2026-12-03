import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import LanguageDetector from "i18next-browser-languagedetector";

import { LANGUAGES_ALLOWED, LANGUAGE_COOKIE } from "./conf";
import resources from "./translations.json";

/**
 * How language works:
 *
 * - Anonymous visitors get the language detected from the cookie or the browser.
 * - A user whose `language` is null gets the detected language saved to their
 *   profile (see useSyncUserLanguage), otherwise their saved language is applied.
 * - Picking a language in the header updates both i18n and the user profile.
 */

const fallbackLng = "en";

i18n
  .use(LanguageDetector)
  .use(initReactI18next)
  .init({
    resources,
    fallbackLng,
    detection: {
      order: ["cookie", "navigator"],
      caches: ["cookie"],
      lookupCookie: LANGUAGE_COOKIE,
      cookieMinutes: 525600,
      cookieOptions: {
        path: "/",
        sameSite: "lax",
      },
    },
    interpolation: {
      escapeValue: false,
    },
    preload: LANGUAGES_ALLOWED,
  })
  .then(() => {
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute(
        "lang",
        i18n.language || fallbackLng,
      );
    }
  })
  .catch(() => {
    throw new Error("i18n initialization failed");
  });

i18n.on("languageChanged", (lng) => {
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("lang", lng);
  }
});

export default i18n;
