import { useTranslation } from "react-i18next";
import { buildHistogram } from "./chartData";

type Props = {
  distribution: Record<string, number>;
  total: number;
  average: number | null;
  label: string;
};

export const Histogram = ({ distribution, total, average, label }: Props) => {
  const { t } = useTranslation();
  const columns = buildHistogram(distribution, total);
  if (columns.length === 0) {
    return null;
  }
  const first = columns[0].step;
  const last = columns[columns.length - 1].step;
  return (
    <div className="forms__chart">
      <p className="forms__chart-stat">
        {average !== null && (
          <span>
            <b>{average}</b> {t("responses.summary.average_label")}
          </span>
        )}
        <span>
          {t("responses.summary.scale_range", { min: first, max: last })}
        </span>
      </p>
      <div className="forms__chart-hist" role="list" aria-label={label}>
        {columns.map((column) => (
          <div
            key={column.step}
            className="forms__chart-hist__col"
            role="listitem"
            aria-label={t("responses.summary.scale_value", {
              step: column.step,
              count: column.count,
              percent: column.percent,
            })}
            title={`${column.step}: ${column.count} (${column.percent}%)`}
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
        {columns.map((column) => (
          <span key={column.step}>{column.step}</span>
        ))}
      </div>
    </div>
  );
};
