import { LANGUAGES } from "./conf";

export const splitLocaleCode = (language: string) => {
  const locale = language.split(/[-_]/);
  return {
    language: locale[0].toLowerCase(),
    region: locale.length === 2 ? locale[1] : undefined,
  };
};

/**
 * "fr-fr" -> "fr-FR", the format expected by CunninghamProvider.
 */
export const capitalizeRegion = (language: string) => {
  const { language: lang, region } = splitLocaleCode(language);
  return lang + (region ? "-" + region.toUpperCase() : "");
};

/**
 * Finds the supported language matching a locale code, ignoring the region
 * ("fr", "fr-FR" and "fr-be" all match "fr-fr").
 */
export const findLanguage = (code?: string | null) => {
  if (!code) {
    return undefined;
  }
  const { language } = splitLocaleCode(code);
  return LANGUAGES.find(
    (lang) => splitLocaleCode(lang.value).language === language,
  );
};
