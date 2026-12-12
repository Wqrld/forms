import {
  Button,
  Spinner,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  flattenResponses,
  useMutationDeleteResponse,
  useResponse,
  useResponses,
} from "@/features/forms/api/hooks";
import { Form } from "@/features/forms/api/types";
import { ResponseDetail } from "./ResponseDetail";
import { ResponsesEmpty } from "./ResponsesEmpty";

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

/** One response at a time, newest first, with previous / next navigation. */
export const ResponsesIndividualView = ({
  form,
  initialId,
}: {
  form: Form;
  /** Response to open first (e.g. the row clicked in the table). */
  initialId: string | null;
}) => {
  const { t } = useTranslation();
  const modals = useModals();
  const { toast } = useToastProvider();
  const [selectedId, setSelectedId] = useState<string | null>(initialId);
  const { data, isLoading, isError, hasNextPage, fetchNextPage } = useResponses(
    form.id,
  );
  const rows = flattenResponses(data);
  const count = data?.pages[0].count ?? rows.length;
  const remove = useMutationDeleteResponse();

  const foundIndex = rows.findIndex((row) => row.id === selectedId);
  const index = foundIndex === -1 ? 0 : foundIndex;
  const current = rows[index];
  const detail = useResponse(form.id, current?.id ?? null);

  // Load more pages when the selected response is not loaded yet or the end is near.
  const needsMore =
    (selectedId !== null && foundIndex === -1) || index >= rows.length - 2;
  useEffect(() => {
    if (needsMore && hasNextPage) {
      fetchNextPage();
    }
  }, [needsMore, hasNextPage, fetchNextPage, rows.length]);

  const newer = index > 0 ? rows[index - 1] : undefined;
  const older = rows[index + 1];

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.closest("input, textarea, select, [role=dialog]")) {
        return;
      }
      if (event.key === "ArrowLeft" && newer) {
        setSelectedId(newer.id);
      } else if (event.key === "ArrowRight" && older) {
        setSelectedId(older.id);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [newer, older]);

  const onDelete = async () => {
    if (!current) {
      return;
    }
    const decision = await modals.deleteConfirmationModal({
      title: t("responses.delete.title"),
      children: t("responses.delete.description"),
    });
    if (decision === "delete") {
      const next = older ?? newer;
      remove.mutate(
        { formId: form.id, responseId: current.id },
        {
          onSuccess: () => {
            toast(t("responses.delete.success"), VariantType.SUCCESS);
            setSelectedId(next?.id ?? null);
          },
        },
      );
    }
  };

  if (isLoading) {
    return (
      <div className="forms__responses__loading">
        <Spinner />
      </div>
    );
  }
  if (isError) {
    return (
      <p className="forms__responses__error" role="alert">
        {t("api.error.unexpected")}
      </p>
    );
  }
  if (!current) {
    return <ResponsesEmpty form={form} />;
  }

  return (
    <section
      className="forms__responses__individual"
      aria-label={t("responses.views.individual")}
    >
      <header className="forms__responses__individual-header">
        <nav
          className="forms__responses__individual-nav"
          aria-label={t("responses.individual.navigation")}
        >
          <Button
            variant="tertiary"
            color="neutral"
            aria-label={t("responses.individual.newer")}
            icon={<Icon name="chevron_left" />}
            disabled={!newer}
            onClick={() => newer && setSelectedId(newer.id)}
          />
          <span className="forms__responses__individual-position">
            {t("responses.individual.position", {
              position: index + 1,
              count,
            })}
          </span>
          <Button
            variant="tertiary"
            color="neutral"
            aria-label={t("responses.individual.older")}
            icon={<Icon name="chevron_right" />}
            disabled={!older}
            onClick={() => older && setSelectedId(older.id)}
          />
        </nav>
        <h3 className="forms__responses__individual-title">
          {t("responses.detail.heading", { number: current.number })}
        </h3>
        {form.abilities.responses_delete && (
          <Button
            variant="secondary"
            color="error"
            disabled={remove.isPending}
            onClick={onDelete}
          >
            {t("responses.delete.label")}
          </Button>
        )}
      </header>
      <div className="forms__responses__individual-body">
        <ResponseDetail
          data={detail.data}
          isLoading={detail.isLoading}
          isError={detail.isError}
        />
      </div>
    </section>
  );
};
