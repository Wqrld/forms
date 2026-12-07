import { useTranslation } from "react-i18next";
import { BarDatum, buildBars } from "./chartData";

type Props = {
  data: BarDatum[];
  /** Number of respondents that answered: the base of the percentages. */
  total: number;
  /** Multiple choice: a respondent can pick several options, so the shares can exceed 100%. */
  multiple?: boolean;
  label: string;
};

export const HorizontalBarChart = ({ data, total, multiple, label }: Props) => {
  const { t } = useTranslation();
  const bars = buildBars(data, total);
  return (
    <div className="forms__chart">
      <ul className="forms__chart-bars" aria-label={label}>
        {bars.map((bar) => (
          <li key={bar.key} className="forms__chart-bar">
            <span className="forms__chart-bar__label" title={bar.label}>
              {bar.label}
            </span>
            <span className="forms__chart-bar__track" aria-hidden="true">
              <span
                className="forms__chart-bar__fill"
                style={{ width: `${bar.width}%` }}
              />
            </span>
            <span className="forms__chart-bar__value">
              <b>{bar.count}</b> ({bar.percent}%)
            </span>
          </li>
        ))}
      </ul>
      {multiple && (
        <p className="forms__chart-note">
          {t("responses.summary.multiple_note")}
        </p>
      )}
    </div>
  );
};
