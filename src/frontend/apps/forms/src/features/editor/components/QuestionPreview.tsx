import { useTranslation } from "react-i18next";
import { Question } from "@/features/forms/api/types";
import { getOptions } from "../utils/questions";

const Placeholder = ({
  text,
  size,
}: {
  text: string;
  size?: "short" | "long" | "date";
}) => (
  <div className={`forms__preview-box forms__preview-box--${size ?? "short"}`}>
    {text}
  </div>
);

/** Scale numbers from min to max, with the two end labels. */
export const scaleSteps = (config: Question["config"]): number[] => {
  const min = typeof config.min === "number" ? config.min : 1;
  const max = typeof config.max === "number" ? config.max : 5;
  return Array.from({ length: Math.max(max - min + 1, 0) }, (_, i) => min + i);
};

/** Respondent-like, non-interactive preview of the answer area of a question. */
export const QuestionPreview = ({ question }: { question: Question }) => {
  const { t } = useTranslation();
  const { config } = question;

  switch (question.type) {
    case "short_text":
      return <Placeholder text={t("editor.preview.short_text")} />;
    case "long_text":
      return <Placeholder text={t("editor.preview.long_text")} size="long" />;
    case "email":
      return <Placeholder text="name@example.org" />;
    case "date":
      return <Placeholder text={t("editor.preview.date")} size="date" />;
    case "time":
      return <Placeholder text={t("editor.preview.time")} size="date" />;
    case "number":
      return <Placeholder text={t("editor.preview.number")} size="date" />;
    case "rating": {
      const max = typeof config.max === "number" ? config.max : 5;
      return (
        <div className="forms__preview-stars" aria-hidden="true">
          {Array.from({ length: max }, (_, i) => (
            <span key={i} className="material-icons">
              star_border
            </span>
          ))}
        </div>
      );
    }
    case "single_choice":
    case "multiple_choice":
      return (
        <ul className="forms__preview-choices">
          {getOptions(config).map((option) => (
            <li key={option.id}>
              <span
                className={`forms__preview-mark forms__preview-mark--${
                  question.type === "single_choice" ? "radio" : "check"
                }`}
              />
              {option.label}
            </li>
          ))}
          {config.allow_other === true && (
            <li>
              <span
                className={`forms__preview-mark forms__preview-mark--${
                  question.type === "single_choice" ? "radio" : "check"
                }`}
              />
              {t("editor.other")}
            </li>
          )}
        </ul>
      );
    case "dropdown":
      return (
        <div className="forms__preview-box forms__preview-box--select">
          <span>{t("editor.preview.dropdown")}</span>
          <span className="material-icons" aria-hidden="true">
            arrow_drop_down
          </span>
        </div>
      );
    case "linear_scale":
      return (
        <div className="forms__preview-scale">
          <span className="forms__preview-scale__label">
            {typeof config.min_label === "string" ? config.min_label : ""}
          </span>
          {scaleSteps(config).map((step) => (
            <div key={step} className="forms__preview-scale__step">
              {step}
              <span className="forms__preview-mark forms__preview-mark--radio" />
            </div>
          ))}
          <span className="forms__preview-scale__label">
            {typeof config.max_label === "string" ? config.max_label : ""}
          </span>
        </div>
      );
    default:
      return null;
  }
};
