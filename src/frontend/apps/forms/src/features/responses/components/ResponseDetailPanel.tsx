import {
  Button,
  Spinner,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import {
  useMutationDeleteResponse,
  useResponse,
} from "@/features/forms/api/hooks";
import { Form } from "@/features/forms/api/types";
import { AnswerCell } from "./ResponsesTableView";

/** Side panel with the full response, labelled by the schema the respondent answered. */
export const ResponseDetailPanel = ({
  form,
  responseId,
  onClose,
}: {
  form: Form;
  responseId: string | null;
  onClose: () => void;
}) => {
  const { t, i18n } = useTranslation();
  const modals = useModals();
  const { toast } = useToastProvider();
  const { data, isLoading, isError } = useResponse(form.id, responseId);
  const remove = useMutationDeleteResponse();

  useEffect(() => {
    if (!responseId) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [responseId, onClose]);

  if (!responseId) {
    return null;
  }

  const onDelete = async () => {
    const decision = await modals.deleteConfirmationModal({
      title: t("responses.delete.title"),
      children: t("responses.delete.description"),
    });
    if (decision === "delete") {
      remove.mutate(
        { formId: form.id, responseId },
        {
          onSuccess: () => {
            toast(t("responses.delete.success"), VariantType.SUCCESS);
            onClose();
          },
        },
      );
    }
  };

  const questions = (data?.schema.questions ?? []).filter(
    (q) => q.type !== "text_block",
  );

  return (
    <>
      <div className="forms__responses__backdrop" onClick={onClose} />
      <aside
        className="forms__responses__panel"
        role="dialog"
        aria-label={t("responses.detail.title")}
      >
        <header className="forms__responses__panel-header">
          <h3 className="forms__responses__panel-title">
            {data
              ? t("responses.detail.heading", { number: data.number })
              : t("responses.detail.title")}
          </h3>
          <Button
            variant="tertiary"
            color="neutral"
            aria-label={t("responses.detail.close")}
            icon={
              <span className="material-icons" aria-hidden="true">
                close
              </span>
            }
            onClick={onClose}
          />
        </header>
        <div className="forms__responses__panel-body">
          {isLoading && <Spinner />}
          {isError && <p role="alert">{t("api.error.unexpected")}</p>}
          {data && (
            <>
              <p className="forms__responses__panel-meta">
                {new Intl.DateTimeFormat(i18n.language, {
                  dateStyle: "long",
                  timeStyle: "short",
                }).format(new Date(data.submitted_at))}
                {data.respondent_email ? ` · ${data.respondent_email}` : ""}
                {` · ${t("responses.detail.version", { version: data.version })}`}
              </p>
              <dl className="forms__responses__answers">
                {questions.map((question) => (
                  <div key={question.id} className="forms__responses__answer">
                    <dt>{question.title}</dt>
                    <dd>
                      {data.answers[question.id] === undefined ? (
                        <span className="forms__responses__muted">
                          {t("responses.detail.no_answer")}
                        </span>
                      ) : (
                        <AnswerCell
                          question={question}
                          value={data.answers[question.id]}
                        />
                      )}
                    </dd>
                  </div>
                ))}
              </dl>
              {Object.keys(data.hidden_values ?? {}).length > 0 && (
                <>
                  <h4 className="forms__responses__panel-sub">
                    {t("responses.detail.hidden")}
                  </h4>
                  <dl className="forms__responses__answers">
                    {Object.entries(data.hidden_values ?? {}).map(
                      ([key, value]) => (
                        <div key={key} className="forms__responses__answer">
                          <dt>
                            <code>{key}</code>
                          </dt>
                          <dd>{value}</dd>
                        </div>
                      ),
                    )}
                  </dl>
                </>
              )}
            </>
          )}
        </div>
        {form.abilities.responses_delete && (
          <footer className="forms__responses__panel-footer">
            <Button
              variant="secondary"
              color="error"
              disabled={remove.isPending}
              onClick={onDelete}
            >
              {t("responses.delete.label")}
            </Button>
          </footer>
        )}
      </aside>
    </>
  );
};
