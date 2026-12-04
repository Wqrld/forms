import { PropsWithChildren } from "react";
import { useTranslation } from "react-i18next";

/** Minimal frame of the public pages: centred column and a small footer, no app header. */
export const RespondShell = ({ children }: PropsWithChildren) => {
  const { t } = useTranslation();
  return (
    <div className="forms__respond">
      <main className="forms__respond-col">{children}</main>
      <footer className="forms__respond-foot">
        <span>{t("respond.powered_by")}</span>
        <span aria-hidden="true">·</span>
        <span>{t("respond.never_passwords")}</span>
      </footer>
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
