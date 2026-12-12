import { useTranslation } from "react-i18next";

/**
 * Forms logo: a clipboard with a checklist, followed by the wordmark.
 * Coloured through the theme logo tokens so it follows light/dark themes.
 */
export const Logo = () => {
  const { t } = useTranslation();
  return (
    <span className="forms__logo">
      <svg className="forms__logo__icon" viewBox="0 0 32 32" aria-hidden="true">
        <rect
          x="5"
          y="3"
          width="22"
          height="26"
          rx="3"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.4"
        />
        <rect x="11" y="1" width="10" height="5" rx="1.5" fill="currentColor" />
        <circle cx="11" cy="14" r="2" fill="currentColor" />
        <rect
          x="15"
          y="13"
          width="8"
          height="2.2"
          rx="1.1"
          fill="currentColor"
        />
        <circle
          cx="11"
          cy="21"
          r="2"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        />
        <rect
          x="15"
          y="20"
          width="8"
          height="2.2"
          rx="1.1"
          fill="currentColor"
        />
      </svg>
      <span className="forms__logo__wordmark">{t("app_title")}</span>
    </span>
  );
};
