import { Badge } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import {
  StateSource,
  statusLabel,
  statusText,
} from "@/features/forms/utils/responseState";

/**
 * The effective state: Draft, Accepting responses, "Opens Mon 12 Jan, 09:00", "Closed on 12 Jan",
 * "Closed · limit reached" or Closed (switched off).
 */
export const FormStatusBadge = ({ form }: { form: StateSource }) => {
  const { t, i18n } = useTranslation();
  return (
    <Badge type={statusLabel(form).type}>
      {statusText(form, t, i18n.language)}
    </Badge>
  );
};
