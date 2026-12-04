import { Spinner } from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { useResponsesSummary } from "@/features/forms/api/hooks";
import { Form, QuestionSummary } from "@/features/forms/api/types";
import { ResponsesEmpty } from "./ResponsesEmpty";

type Bar = { key: string; label: string; count: number };

const percent = (count: number, total: number) =>
  total > 0 ? Math.round((count / total) * 100) : 0;

const BarList = ({ bars, total }: { bars: Bar[]; total: number }) => (
  <ul className="forms__summary-bars">
    {bars.map((bar) => {
      const pct = percent(bar.count, total);
      return (
        <li key={bar.key} className="forms__summary-bar">
          <span className="forms__summary-bar__label">{bar.label}</span>
          <span className="forms__summary-bar__track" aria-hidden="true">
            <span
              className="forms__summary-bar__fill"
              style={{ width: `${pct}%` }}
            />
          </span>
          <span className="forms__summary-bar__value">
            {bar.count} · {pct}%
          </span>
        </li>
      );
    })}
  </ul>
);

const TextAnswers = ({ answers, count }: { answers: string[]; count: number }) => {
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
      {count > answers.length && (
        <p className="forms__summary-more">
          {t("responses.summary.more", { count: count - answers.length })}
        </p>
      )}
    </>
  );
};

const SummaryCard = ({ summary }: { summary: QuestionSummary }) => {
  const { t } = useTranslation();
  let body: React.ReactNode;
  if ("options" in summary) {
    const bars: Bar[] = summary.options.map((o) => ({
      key: o.id,
      label: o.label,
      count: o.count,
    }));
    return (
      <Card summary={summary}>
        <BarList bars={bars} total={summary.count} />
        {summary.other.length > 0 && (
          <>
            <p className="forms__summary-subtitle">{t("responses.summary.other")}</p>
            <TextAnswers answers={summary.other} count={summary.other.length} />
          </>
        )}
      </Card>
    );
  }
  if ("distribution" in summary) {
    const bars: Bar[] = Object.entries(summary.distribution).map(([step, count]) => ({
      key: step,
      label: step,
      count,
    }));
    body = (
      <>
        {summary.average !== null && (
          <p className="forms__summary-subtitle">
            {t("responses.summary.average", { value: summary.average })}
          </p>
        )}
        <BarList bars={bars} total={summary.count} />
      </>
    );
  } else {
    body = (
      <TextAnswers
        answers={summary.answers.map((answer) => String(answer))}
        count={summary.count}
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
        <SummaryCard key={summary.id} summary={summary} />
      ))}
    </div>
  );
};
