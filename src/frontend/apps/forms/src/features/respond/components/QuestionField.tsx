import { useTranslation } from "react-i18next";
import { scaleSteps } from "@/features/editor/components/QuestionPreview";
import { getOptions } from "@/features/editor/utils/questions";
import { PublicQuestion } from "../api/types";
import {
  ChoiceDraft,
  Draft,
  MultiDraft,
  OTHER,
  emptyDraft,
} from "../utils/answers";

type Props = {
  question: PublicQuestion;
  draft: Draft | undefined;
  /** Error code of the question (`required`, `too_long`…). */
  error?: string;
  onChange: (draft: Draft) => void;
};

/** Id of the first control of a question, focused when it has an error. */
export const controlId = (question: PublicQuestion) => `r_${question.id}`;

const GROUP_TYPES = [
  "single_choice",
  "multiple_choice",
  "linear_scale",
  "rating",
];

export const QuestionField = ({ question, draft, error, onChange }: Props) => {
  const { t } = useTranslation();
  const id = controlId(question);
  const helpId = `${id}_help`;
  const errorId = `${id}_error`;
  const describedBy =
    [question.description && helpId, error && errorId]
      .filter(Boolean)
      .join(" ") || undefined;

  if (question.type === "text_block") {
    return (
      <div className="forms__respond-text">
        <h2>{question.title}</h2>
        {question.description && <p>{question.description}</p>}
      </div>
    );
  }

  const value = draft ?? emptyDraft(question);
  const aria = {
    "aria-describedby": describedBy,
    "aria-invalid": error ? true : undefined,
    "aria-required": question.required ? true : undefined,
  };
  const { config, validation } = question;
  const kind = validation?.kind;

  const title = (
    <>
      {question.title}
      {question.required && (
        <span className="forms__respond-req" aria-hidden="true">
          {" *"}
        </span>
      )}
    </>
  );

  let control: React.ReactNode;
  switch (question.type) {
    case "short_text":
    case "email": {
      const type =
        question.type === "email" || kind === "email"
          ? "email"
          : kind === "url"
            ? "url"
            : kind === "number"
              ? "number"
              : "text";
      control = (
        <input
          className="forms__respond-input"
          id={id}
          name={question.id}
          type={type}
          inputMode={type === "number" ? "decimal" : undefined}
          step={type === "number" ? "any" : undefined}
          autoComplete={type === "email" ? "email" : "off"}
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        />
      );
      break;
    }
    case "long_text":
      control = (
        <textarea
          className="forms__respond-input"
          id={id}
          name={question.id}
          rows={4}
          maxLength={
            typeof config.max_length === "number"
              ? config.max_length
              : undefined
          }
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        />
      );
      break;
    case "date":
      control = (
        <input
          className="forms__respond-input forms__respond-input--date"
          id={id}
          name={question.id}
          type="date"
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        />
      );
      break;
    case "number":
      control = (
        <input
          className="forms__respond-input forms__respond-input--number"
          id={id}
          name={question.id}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        />
      );
      break;
    case "time":
      control = (
        <input
          className="forms__respond-input forms__respond-input--time"
          id={id}
          name={question.id}
          type="time"
          min={typeof config.min === "string" ? config.min : undefined}
          max={typeof config.max === "string" ? config.max : undefined}
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        />
      );
      break;
    case "rating": {
      const max = typeof config.max === "number" ? config.max : 5;
      const current = Number(value) || 0;
      control = (
        <div className="forms__respond-rating">
          {Array.from({ length: max }, (_, i) => i + 1).map((step) => (
            <label key={step} className="forms__respond-rating-step">
              <input
                className="forms__visually-hidden"
                type="radio"
                name={question.id}
                id={step === 1 ? id : undefined}
                value={step}
                checked={current === step}
                aria-label={t("respond.rating_value", { value: step, max })}
                onChange={() => onChange(String(step))}
                {...aria}
              />
              <span className="material-icons" aria-hidden="true">
                {step <= current ? "star" : "star_border"}
              </span>
            </label>
          ))}
          {!question.required && current > 0 && (
            <button
              type="button"
              className="forms__respond-rating-clear"
              onClick={() => onChange("")}
            >
              {t("respond.clear")}
            </button>
          )}
        </div>
      );
      break;
    }
    case "dropdown":
      control = (
        <select
          className="forms__respond-input forms__respond-input--select"
          id={id}
          name={question.id}
          value={value as string}
          onChange={(e) => onChange(e.target.value)}
          {...aria}
        >
          <option value="">{t("respond.choose")}</option>
          {getOptions(config).map((option) => (
            <option key={option.id} value={option.id}>
              {option.label}
            </option>
          ))}
        </select>
      );
      break;
    case "single_choice": {
      const draftValue = value as ChoiceDraft;
      control = (
        <div className="forms__respond-choices">
          {getOptions(config).map((option, index) => (
            <label key={option.id} className="forms__respond-choice">
              <input
                type="radio"
                name={question.id}
                id={index === 0 ? id : undefined}
                checked={draftValue.choice === option.id}
                onChange={() => onChange({ ...draftValue, choice: option.id })}
                {...aria}
              />
              <span>{option.label}</span>
            </label>
          ))}
          {config.allow_other === true && (
            <div className="forms__respond-choice">
              <input
                type="radio"
                name={question.id}
                id={`${id}_other_radio`}
                aria-label={t("respond.other")}
                checked={draftValue.choice === OTHER}
                onChange={() => onChange({ ...draftValue, choice: OTHER })}
                {...aria}
              />
              <label htmlFor={`${id}_other_radio`}>{t("respond.other")}</label>
              <input
                className="forms__respond-input forms__respond-input--other"
                type="text"
                aria-label={t("respond.other_text")}
                value={draftValue.other}
                onChange={(e) =>
                  onChange({ choice: OTHER, other: e.target.value })
                }
              />
            </div>
          )}
        </div>
      );
      break;
    }
    case "multiple_choice": {
      const draftValue = value as MultiDraft;
      const toggle = (optionId: string) =>
        onChange({
          ...draftValue,
          options: draftValue.options.includes(optionId)
            ? draftValue.options.filter((o) => o !== optionId)
            : [...draftValue.options, optionId],
        });
      control = (
        <div className="forms__respond-choices">
          {getOptions(config).map((option, index) => (
            <label key={option.id} className="forms__respond-choice">
              <input
                type="checkbox"
                name={question.id}
                id={index === 0 ? id : undefined}
                checked={draftValue.options.includes(option.id)}
                onChange={() => toggle(option.id)}
                aria-invalid={aria["aria-invalid"]}
              />
              <span>{option.label}</span>
            </label>
          ))}
          {config.allow_other === true && (
            <div className="forms__respond-choice">
              <input
                type="checkbox"
                id={`${id}_other_check`}
                checked={draftValue.otherOn}
                onChange={(e) =>
                  onChange({ ...draftValue, otherOn: e.target.checked })
                }
              />
              <label htmlFor={`${id}_other_check`}>{t("respond.other")}</label>
              <input
                className="forms__respond-input forms__respond-input--other"
                type="text"
                aria-label={t("respond.other_text")}
                value={draftValue.other}
                onChange={(e) =>
                  onChange({
                    ...draftValue,
                    otherOn: true,
                    other: e.target.value,
                  })
                }
              />
            </div>
          )}
        </div>
      );
      break;
    }
    case "linear_scale": {
      const steps = scaleSteps(config);
      control = (
        <div className="forms__respond-scale">
          {typeof config.min_label === "string" && config.min_label && (
            <span className="forms__respond-scale-end">{config.min_label}</span>
          )}
          {steps.map((step, index) => (
            <label key={step} className="forms__respond-scale-step">
              <span>{step}</span>
              <input
                type="radio"
                name={question.id}
                id={index === 0 ? id : undefined}
                checked={value === String(step)}
                onChange={() => onChange(String(step))}
                {...aria}
              />
            </label>
          ))}
          {typeof config.max_label === "string" && config.max_label && (
            <span className="forms__respond-scale-end">{config.max_label}</span>
          )}
        </div>
      );
      break;
    }
    default:
      control = null;
  }

  const help = question.description ? (
    <p className="forms__respond-help" id={helpId}>
      {question.description}
    </p>
  ) : null;
  const errorText = error ? (
    <p className="forms__respond-error" id={errorId}>
      <span className="material-icons" aria-hidden="true">
        error_outline
      </span>
      {t(
        `respond.errors.${question.type === "number" && error === "invalid_type" ? "invalid_number" : error}`,
        { defaultValue: t("respond.errors.invalid") },
      )}
    </p>
  ) : null;
  const className = `forms__respond-question${error ? " forms__respond-question--error" : ""}`;

  if (GROUP_TYPES.includes(question.type)) {
    return (
      <fieldset
        className={className}
        id={`q_${question.id}`}
        aria-describedby={describedBy}
      >
        <legend className="forms__respond-label">{title}</legend>
        {help}
        {control}
        {errorText}
      </fieldset>
    );
  }
  return (
    <div className={className} id={`q_${question.id}`}>
      <label className="forms__respond-label" htmlFor={id}>
        {title}
      </label>
      {help}
      {control}
      {errorText}
    </div>
  );
};
