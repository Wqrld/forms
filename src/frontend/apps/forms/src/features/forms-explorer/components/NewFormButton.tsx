import { Button } from "@gouvfr-lasuite/ui-components";
import { useRouter } from "next/router";
import { useTranslation } from "react-i18next";
import { useMutationCreateForm } from "@/features/forms/api/hooks";

/** Create a form right away (no modal) and open it in the editor. */
export const NewFormButton = ({ fullWidth }: { fullWidth?: boolean }) => {
  const { t } = useTranslation();
  const router = useRouter();
  const create = useMutationCreateForm();

  return (
    <Button
      color="brand"
      className="forms__new-form"
      fullWidth={fullWidth}
      disabled={create.isPending}
      icon={
        <span className="material-icons" aria-hidden="true">
          add
        </span>
      }
      onClick={() =>
        create.mutate(undefined, {
          onSuccess: (form) => router.push(`/forms/${form.id}/edit?new=1`),
        })
      }
    >
      {t("explorer.new_form")}
    </Button>
  );
};
