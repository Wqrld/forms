import { Spinner, Switch } from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ResponseDetail as ResponseDetailData } from "@/features/forms/api/types";
import { AnswerCell } from "./ResponsesTableView";

/** One response as cards, labelled by the schema the respondent answered. */
export const ResponseDetail = ({
  data,
  isLoading,
  isError,
}: {
  data: ResponseDetailData | undefined;
  isLoading: boolean;
  isError: boolean;
}) => {
  const { t, i18n } = useTranslation();
  const [onlyAnswered, setOnlyAnswered] = useState(false);
  if (isLoading) {
    return <Spinner />;
  }
  if (isError || !data) {
    return <p role="alert">{t("api.error.unexpected")}</p>;
  }
  const questions = data.schema.questions.filter(
    (q) => q.type !== "text_block",
  );
  const answered = questions.filter((q) => {
    const value = data.answers[q.id];
    return value !== undefined && value !== null && value !== "";
  });
  const visible = onlyAnswered ? answered : questions;
  const hidden = Object.entries(data.hidden_values ?? {});
  const date = new Intl.DateTimeFormat(i18n.language, {
    dateStyle: "long",
    timeStyle: "short",
  }).format(new Date(data.submitted_at));

  return (
    <>
      <dl className="forms__responses__meta">
        <div>
          <dt>{t("responses.detail.submitted")}</dt>
          <dd>{date}</dd>
        </div>
        <div>
          <dt>{t("responses.detail.respondent")}</dt>
          <dd>
            {data.respondent_email ?? (
              <span className="forms__responses__muted">
                {t("responses.detail.anonymous")}
              </span>
            )}
          </dd>
        </div>
        <div>
          <dt>{t("responses.detail.form_version")}</dt>
          <dd>{data.version}</dd>
        </div>
      </dl>

      <div className="forms__responses__detail-bar">
        <span className="forms__responses__muted">
          {t("responses.detail.answered", {
            answered: answered.length,
            total: questions.length,
          })}
        </span>
        <Switch
          label={t("responses.detail.only_answered")}
          labelSide="left"
          checked={onlyAnswered}
          onChange={(event) => setOnlyAnswered(event.target.checked)}
        />
      </div>

      <ol className="forms__responses__cards">
        {visible.map((question) => {
          const value = data.answers[question.id];
          const empty = value === undefined || value === null || value === "";
          return (
            <li key={question.id} className="forms__responses__card">
              <h4 className="forms__responses__card-title">
                {question.title || t("editor.untitled_question")}
                {question.required && (
                  <span
                    className="forms__responses__required"
                    title={t("responses.detail.required")}
                  >
                    {" *"}
                  </span>
                )}
              </h4>
              {question.description && (
                <p className="forms__responses__card-help">
                  {question.description}
                </p>
              )}
              <div className="forms__responses__card-answer">
                {empty ? (
                  <span className="forms__responses__muted">
                    {t("responses.detail.no_answer")}
                  </span>
                ) : (
                  <AnswerCell question={question} value={value} />
                )}
              </div>
            </li>
          );
        })}
      </ol>

      {hidden.length > 0 && (
        <>
          <h4 className="forms__responses__panel-sub">
            {t("responses.detail.hidden")}
          </h4>
          <dl className="forms__responses__answers">
            {hidden.map(([key, value]) => (
              <div key={key} className="forms__responses__answer">
                <dt>
                  <code>{key}</code>
                </dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </>
  );
};
