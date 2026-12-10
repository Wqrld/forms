import { useTranslation } from "react-i18next";

/** Times given, most frequent first. */
export const TimeList = ({
  times,
  label,
}: {
  times: { value: string; count: number }[];
  label: string;
}) => {
  const { t } = useTranslation();
  return (
    <ul className="forms__chart-dates" aria-label={label}>
      {times.map((time) => (
        <li key={time.value} className="forms__chart-date">
          <span>{time.value}</span>
          {time.count > 1 && (
            <span className="forms__chart-date__count">
              {t("responses.summary.date_times", { count: time.count })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
};
