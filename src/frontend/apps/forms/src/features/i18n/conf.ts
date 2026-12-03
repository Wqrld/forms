export const LANGUAGES = [
  { label: "English", value: "en-us", shortLabel: "EN" },
  { label: "Français", value: "fr-fr", shortLabel: "FR" },
  { label: "Nederlands", value: "nl-nl", shortLabel: "NL" },
];

export const LANGUAGES_ALLOWED = LANGUAGES.map((language) => language.value);
export const LANGUAGE_COOKIE = "forms_language";
