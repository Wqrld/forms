import { useTranslation } from "react-i18next";
import { formatDate, groupDates } from "./chartData";

export const DateList = ({
  answers,
  label,
}: {
  answers: string[];
  label: string;
}) => {
  const { t, i18n } = useTranslation();
  const groups = groupDates(answers);
  return (
    <ul className="forms__chart-dates" aria-label={label}>
      {groups.map((group) => (
        <li key={group.value} className="forms__chart-date">
          <span>{formatDate(group.value, i18n.language)}</span>
          {group.count > 1 && (
            <span className="forms__chart-date__count">
              {t("responses.summary.date_times", { count: group.count })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
};
