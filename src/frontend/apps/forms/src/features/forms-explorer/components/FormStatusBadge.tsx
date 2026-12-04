import { Badge } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { FormListItem } from "@/features/forms/api/types";

/** Draft (never published), Accepting responses, or Closed. */
export const FormStatusBadge = ({
  form,
}: {
  form: Pick<FormListItem, "status" | "accepting_responses">;
}) => {
  const { t } = useTranslation();
  if (form.status === "draft") {
    return <Badge type="info">{t("form.status.draft")}</Badge>;
  }
  if (form.status === "published" && form.accepting_responses) {
    return <Badge type="success">{t("form.status.accepting")}</Badge>;
  }
  return <Badge type="neutral">{t("form.status.closed")}</Badge>;
};
