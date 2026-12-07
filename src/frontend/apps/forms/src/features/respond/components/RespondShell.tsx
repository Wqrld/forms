import { useRouter } from "next/router";
import { PropsWithChildren, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { EMBED_BODY_CLASS, isEmbedMode } from "../utils/embed";

/**
 * Minimal frame of the public pages: centred column and a small footer, no app header.
 * With `?embed=1` (iframe of a host page) the footer is dropped and the layout is compact
 * and transparent. The page state (confirmation, "submit another") never navigates, so it
 * stays inside the iframe.
 */
export const RespondShell = ({ children }: PropsWithChildren) => {
  const { t } = useTranslation();
  const embed = isEmbedMode(useRouter().query.embed);
  useEffect(() => {
    document.body.classList.toggle(EMBED_BODY_CLASS, embed);
    return () => document.body.classList.remove(EMBED_BODY_CLASS);
  }, [embed]);
  return (
    <div className={`forms__respond${embed ? " forms__respond--embed" : ""}`}>
      <main className="forms__respond-col">{children}</main>
      {!embed && (
        <footer className="forms__respond-foot">
          <span>{t("respond.powered_by")}</span>
          <span aria-hidden="true">·</span>
          <span>{t("respond.never_passwords")}</span>
        </footer>
      )}
    </div>
  );
};

export const RespondHeader = ({
  title,
  description,
  showRequired,
}: {
  title: string;
  description?: string;
  showRequired?: boolean;
}) => {
  const { t } = useTranslation();
  return (
    <header className="forms__respond-head">
      <h1>{title}</h1>
      {description && <p>{description}</p>}
      {showRequired && (
        <span className="forms__respond-help">
          <span className="forms__respond-req">*</span> {t("respond.required")}
        </span>
      )}
    </header>
  );
};
