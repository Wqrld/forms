import { useTranslation } from "react-i18next";
import { QuestionSummary } from "@/features/forms/api/types";
import { buildNumberColumns, formatStat } from "./chartData";

type Props = {
  summary: Extract<QuestionSummary, { bins: unknown }>;
  label: string;
};

/** Total, average, lowest and highest of a number question, then its histogram. */
export const NumberSummary = ({ summary, label }: Props) => {
  const { t, i18n } = useTranslation();
  const locale = i18n.language;
  const stats: [string, number | null][] = [
    [t("responses.summary.sum"), summary.sum],
    [t("responses.summary.mean"), summary.average],
    [t("responses.summary.min"), summary.min],
    [t("responses.summary.max"), summary.max],
  ];
  const columns = buildNumberColumns(summary.bins, summary.count, locale);
  return (
    <div className="forms__chart">
      <dl className="forms__chart-numbers">
        {stats.map(([name, value]) => (
          <div key={name} className="forms__chart-number">
            <dt>{name}</dt>
            <dd>{value === null ? "–" : formatStat(value, locale)}</dd>
          </div>
        ))}
      </dl>
      <div className="forms__chart-hist" role="list" aria-label={label}>
        {columns.map((column, index) => (
          <div
            key={index}
            className="forms__chart-hist__col"
            role="listitem"
            aria-label={t("responses.summary.scale_value", {
              step: column.range,
              count: column.count,
              percent: column.percent,
            })}
            title={`${column.range}: ${column.count} (${column.percent}%)`}
          >
            <span className="forms__chart-hist__count" aria-hidden="true">
              {column.count}
            </span>
            <span
              className="forms__chart-hist__bar"
              style={{ height: `${column.height}%` }}
              aria-hidden="true"
            />
          </div>
        ))}
      </div>
      <div className="forms__chart-hist__axis" aria-hidden="true">
        {columns.map((column, index) => (
          <span key={index}>{column.label}</span>
        ))}
      </div>
    </div>
  );
};
