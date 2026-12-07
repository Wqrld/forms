import {
  Button,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { Form } from "@/features/forms/api/types";

/** Shown while a form has no response; offers the respond link once the form is published. */
export const ResponsesEmpty = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const isPublished = form.status !== "draft" && form.current_version !== null;

  const copyLink = async () => {
    await navigator.clipboard.writeText(
      `${window.location.origin}/f/${form.slug}`,
    );
    toast(t("form.copy_link.success"), VariantType.SUCCESS);
  };

  return (
    <div className="forms__responses__empty">
      <span className="material-icons" aria-hidden="true">
        inbox
      </span>
      <p className="forms__responses__empty-title">
        {t("responses.empty.title")}
      </p>
      <p className="forms__responses__empty-text">
        {isPublished
          ? t("responses.empty.published")
          : t("responses.empty.draft")}
      </p>
      {isPublished && (
        <>
          <code className="forms__responses__empty-link">
            {`${typeof window === "undefined" ? "" : window.location.origin}/f/${form.slug}`}
          </code>
          <Button variant="secondary" color="neutral" onClick={copyLink}>
            {t("form.copy_link.label")}
          </Button>
        </>
      )}
    </div>
  );
};
