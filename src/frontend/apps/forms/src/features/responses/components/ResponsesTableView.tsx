import { Button, Input, Select, Spinner } from "@gouvfr-lasuite/ui-components";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  flattenResponses,
  useResponses,
  useResponsesSummary,
} from "@/features/forms/api/hooks";
import { Form, Question } from "@/features/forms/api/types";
import {
  SUBMITTED_PERIODS,
  SubmittedPeriod,
  periodToSubmittedAfter,
} from "../utils/filters";
import { hiddenColumns } from "../utils/hiddenColumns";
import { formatAnswer } from "../utils/formatAnswer";
import { ResponseDetailPanel } from "./ResponseDetailPanel";
import { ResponsesEmpty } from "./ResponsesEmpty";

export const AnswerCell = ({
  question,
  value,
}: {
  question: Pick<Question, "type" | "config">;
  value: unknown;
}) => {
  const { t, i18n } = useTranslation();
  const parts = formatAnswer(question, value, {
    other: t("responses.other"),
    locale: i18n.language,
  });
  return (
    <>
      {parts.map((part, index) => (
        <span
          key={index}
          className={part.muted ? "forms__responses__muted" : undefined}
        >
          {index > 0 && ", "}
          {part.text}
        </span>
      ))}
    </>
  );
};

const SEARCH_DEBOUNCE_MS = 300;

export const ResponsesTableView = ({ form }: { form: Form }) => {
  const { t, i18n } = useTranslation();
  const [openId, setOpenId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [search, setSearch] = useState("");
  const [period, setPeriod] = useState<SubmittedPeriod>("all");
  useEffect(() => {
    const timer = setTimeout(() => setSearch(input.trim()), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [input]);
  const filtersActive = search !== "" || period !== "all";
  // Computed when the period changes only, so the query key stays stable between renders.
  const [submittedAfter, setSubmittedAfter] = useState<string | undefined>();
  useEffect(() => {
    setSubmittedAfter(periodToSubmittedAfter(period));
  }, [period]);
  const {
    data,
    isLoading,
    isError,
    hasNextPage,
    fetchNextPage,
    isFetchingNextPage,
  } = useResponses(form.id, { q: search, submittedAfter });
  const rows = flattenResponses(data);
  // Columns come from the published versions (as the answers do), not from the draft.
  const summary = useResponsesSummary(form.id);
  const columns: (Pick<Question, "id" | "type" | "config"> & {
    title: string;
  })[] = summary.data
    ? summary.data.questions.map((q) => ({
        id: q.id,
        type: q.type,
        title: q.title,
        config: "options" in q ? { options: q.options } : {},
      }))
    : form.questions.filter((q) => q.type !== "text_block");
  // Hidden fields: the keys of the rows (they may no longer be in the settings) and the current
  // ones, after the question columns.
  const hiddenKeys = hiddenColumns(form, rows);
  const hasEmails = rows.some((row) => row.respondent_email);
  const dateFormat = new Intl.DateTimeFormat(i18n.language, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  let body: React.ReactNode;
  if (isLoading || summary.isLoading) {
    body = (
      <div className="forms__responses__loading">
        <Spinner />
      </div>
    );
  } else if (isError) {
    body = (
      <p className="forms__responses__error" role="alert">
        {t("api.error.unexpected")}
      </p>
    );
  } else if (rows.length === 0) {
    body = filtersActive ? (
      <p className="forms__responses__no-match">
        {t("responses.table.no_match")}
      </p>
    ) : (
      <ResponsesEmpty form={form} />
    );
  } else {
    body = (
      <>
        <div className="forms__responses__table-wrap">
          <table className="forms__responses__table">
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">{t("responses.table.submitted_at")}</th>
                {hasEmails && <th scope="col">{t("responses.table.email")}</th>}
                {columns.map((question) => (
                  <th key={question.id} scope="col" title={question.title}>
                    {question.title || t("editor.untitled_question")}
                  </th>
                ))}
                {hiddenKeys.map((key) => (
                  <th key={`h:${key}`} scope="col" title={key}>
                    <code>{key}</code>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr
                  key={row.id}
                  className="forms__responses__row"
                  tabIndex={0}
                  onClick={() => setOpenId(row.id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") {
                      setOpenId(row.id);
                    }
                  }}
                >
                  <td>{row.number}</td>
                  <td>{dateFormat.format(new Date(row.submitted_at))}</td>
                  {hasEmails && <td>{row.respondent_email}</td>}
                  {columns.map((question) => (
                    <td key={question.id}>
                      <AnswerCell
                        question={question}
                        value={row.answers[question.id]}
                      />
                    </td>
                  ))}
                  {hiddenKeys.map((key) => (
                    <td key={`h:${key}`}>{row.hidden_values?.[key]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="forms__responses__more">
          <span className="forms__responses__more-count">
            {t("responses.table.shown", {
              shown: rows.length,
              count: data?.pages[0].count ?? rows.length,
            })}
          </span>
          {hasNextPage && (
            <Button
              variant="secondary"
              color="neutral"
              disabled={isFetchingNextPage}
              onClick={() => fetchNextPage()}
            >
              {t("responses.table.load_more")}
            </Button>
          )}
        </div>
        <ResponseDetailPanel
          form={form}
          responseId={openId}
          onClose={() => setOpenId(null)}
        />
      </>
    );
  }

  return (
    <>
      <div className="forms__responses__filters">
        <Input
          className="forms__responses__search"
          label={t("responses.table.search")}
          type="search"
          value={input}
          onChange={(event) => setInput(event.target.value)}
        />
        <Select
          clearable={false}
          label={t("responses.table.period")}
          value={period}
          options={SUBMITTED_PERIODS.map((value) => ({
            value,
            label: t(`responses.table.periods.${value}`),
          }))}
          onChange={(event) =>
            setPeriod(String(event.target.value) as SubmittedPeriod)
          }
        />
      </div>
      {body}
    </>
  );
};
