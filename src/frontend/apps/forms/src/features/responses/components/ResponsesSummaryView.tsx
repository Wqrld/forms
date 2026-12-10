import { Button, Spinner } from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useResponsesSummary } from "@/features/forms/api/hooks";
import { Form, QuestionSummary } from "@/features/forms/api/types";
import {
  DateList,
  Histogram,
  HorizontalBarChart,
  NumberSummary,
  TimeList,
} from "./charts";
import { QuestionTextsModal } from "./QuestionTextsModal";
import { ResponsesEmpty } from "./ResponsesEmpty";

type OpenTexts = (question: { id: string; title: string }) => void;

const TextAnswers = ({
  answers,
  count,
  onSeeAll,
}: {
  answers: string[];
  count: number;
  /** Opens every answer; without it, the remaining count is only mentioned. */
  onSeeAll?: () => void;
}) => {
  const { t } = useTranslation();
  return (
    <>
      <ul className="forms__summary-texts">
        {answers.map((answer, index) => (
          <li key={index} className="forms__summary-text">
            {answer}
          </li>
        ))}
      </ul>
      {count > answers.length && !onSeeAll && (
        <p className="forms__summary-more">
          {t("responses.summary.more", { count: count - answers.length })}
        </p>
      )}
      {onSeeAll && count > answers.length && (
        <div className="forms__summary-more">
          <Button
            variant="secondary"
            color="neutral"
            size="small"
            onClick={onSeeAll}
          >
            {t("responses.summary.see_all", { count })}
          </Button>
        </div>
      )}
    </>
  );
};

const TEXT_TYPES = new Set(["short_text", "long_text", "email"]);

const SummaryCard = ({
  summary,
  onOpenTexts,
}: {
  summary: QuestionSummary;
  onOpenTexts: OpenTexts;
}) => {
  const { t } = useTranslation();
  let body: React.ReactNode;
  if ("options" in summary) {
    body = (
      <>
        <HorizontalBarChart
          label={summary.title}
          data={summary.options.map((o) => ({
            key: o.id,
            label: o.label,
            count: o.count,
          }))}
          total={summary.count}
          multiple={summary.type === "multiple_choice"}
        />
        {summary.other.length > 0 && (
          <>
            <p className="forms__summary-subtitle">
              {t("responses.summary.other")}
            </p>
            <TextAnswers answers={summary.other} count={summary.other.length} />
          </>
        )}
      </>
    );
  } else if ("distribution" in summary) {
    body = (
      <Histogram
        label={summary.title}
        distribution={summary.distribution}
        total={summary.count}
        average={summary.average}
      />
    );
  } else if ("bins" in summary) {
    body = <NumberSummary label={summary.title} summary={summary} />;
  } else if ("times" in summary) {
    body = <TimeList label={summary.title} times={summary.times} />;
  } else if (summary.type === "date") {
    body = (
      <DateList
        label={summary.title}
        answers={summary.answers.map((answer) => String(answer))}
      />
    );
  } else {
    body = (
      <TextAnswers
        answers={summary.answers.map((answer) => String(answer))}
        count={summary.count}
        onSeeAll={
          TEXT_TYPES.has(summary.type)
            ? () => onOpenTexts({ id: summary.id, title: summary.title })
            : undefined
        }
      />
    );
  }
  return <Card summary={summary}>{body}</Card>;
};

const Card = ({
  summary,
  children,
}: {
  summary: QuestionSummary;
  children: React.ReactNode;
}) => {
  const { t } = useTranslation();
  return (
    <section className="forms__summary-card">
      <h3 className="forms__summary-card__title">{summary.title}</h3>
      <p className="forms__summary-card__meta">
        {t("responses.summary.answered", { count: summary.count })}
      </p>
      {summary.count > 0 && children}
    </section>
  );
};

export const ResponsesSummaryView = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const { data, isLoading, isError } = useResponsesSummary(form.id);
  const [textsOf, setTextsOf] = useState<{ id: string; title: string } | null>(
    null,
  );

  if (isLoading) {
    return (
      <div className="forms__responses__loading">
        <Spinner />
      </div>
    );
  }
  if (isError || !data) {
    return (
      <p className="forms__responses__error" role="alert">
        {t("api.error.unexpected")}
      </p>
    );
  }
  if (data.response_count === 0) {
    return <ResponsesEmpty form={form} />;
  }
  return (
    <div className="forms__summary">
      {data.questions.map((summary) => (
        <SummaryCard
          key={summary.id}
          summary={summary}
          onOpenTexts={setTextsOf}
        />
      ))}
      <QuestionTextsModal
        formId={form.id}
        question={textsOf}
        onClose={() => setTextsOf(null)}
      />
    </div>
  );
};
