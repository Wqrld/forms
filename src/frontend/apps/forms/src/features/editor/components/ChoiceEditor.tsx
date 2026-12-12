import { Button } from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Question, QuestionConfig } from "@/features/forms/api/types";
import {
  getOptions,
  newOptionId,
  normalizeChoiceConfig,
} from "../utils/questions";

/** Inline editing of the options of a choice question (active block). */
export const ChoiceEditor = ({
  question,
  onChange,
}: {
  question: Question;
  onChange: (config: QuestionConfig) => void;
}) => {
  const { t } = useTranslation();
  const options = getOptions(question.config);
  const [focusId, setFocusId] = useState<string | null>(null);
  const markClass =
    question.type === "multiple_choice"
      ? "check"
      : question.type === "dropdown"
        ? "none"
        : "radio";

  const commit = (next: typeof options, extra: QuestionConfig = {}) =>
    onChange(
      normalizeChoiceConfig(question.type, {
        ...question.config,
        ...extra,
        options: next,
      }),
    );

  const add = () => {
    const id = newOptionId(options.map((o) => o.id));
    setFocusId(id);
    commit([
      ...options,
      { id, label: t("editor.option_n", { n: options.length + 1 }) },
    ]);
  };

  return (
    <div className="forms__choice-editor">
      {options.map((option, index) => (
        <div key={option.id} className="forms__choice-editor__row">
          {markClass === "none" ? (
            <span className="forms__choice-editor__n">{index + 1}.</span>
          ) : (
            <span
              className={`forms__preview-mark forms__preview-mark--${markClass}`}
            />
          )}
          <input
            className="forms__choice-editor__input"
            value={option.label}
            maxLength={500}
            aria-label={t("editor.option_label", { n: index + 1 })}
            ref={(el) => {
              if (el && focusId === option.id) {
                el.focus();
                el.select();
                setFocusId(null);
              }
            }}
            onChange={(event) =>
              commit(
                options.map((o) =>
                  o.id === option.id ? { ...o, label: event.target.value } : o,
                ),
              )
            }
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                add();
              }
            }}
          />
          <Button
            variant="tertiary"
            color="neutral"
            size="small"
            disabled={options.length <= 1}
            aria-label={t("editor.remove_option", { n: index + 1 })}
            icon={
              <span className="material-icons" aria-hidden="true">
                close
              </span>
            }
            onClick={() => commit(options.filter((o) => o.id !== option.id))}
          />
        </div>
      ))}
      <div className="forms__choice-editor__row">
        {markClass !== "none" && (
          <span
            className={`forms__preview-mark forms__preview-mark--${markClass}`}
          />
        )}
        <Button variant="tertiary" size="small" onClick={add}>
          {t("editor.add_option")}
        </Button>
        {question.type !== "dropdown" &&
          question.config.allow_other !== true && (
            <>
              <span className="forms__choice-editor__or">{t("editor.or")}</span>
              <Button
                variant="tertiary"
                size="small"
                onClick={() =>
                  onChange({ ...question.config, allow_other: true })
                }
              >
                {t("editor.add_other")}
              </Button>
            </>
          )}
      </div>
      {question.config.allow_other === true && (
        <div className="forms__choice-editor__row forms__choice-editor__row--other">
          <span
            className={`forms__preview-mark forms__preview-mark--${markClass}`}
          />
          <span className="forms__choice-editor__other">
            {t("editor.other")}
          </span>
          <Button
            variant="tertiary"
            color="neutral"
            size="small"
            aria-label={t("editor.remove_other")}
            icon={
              <span className="material-icons" aria-hidden="true">
                close
              </span>
            }
            onClick={() => onChange({ ...question.config, allow_other: false })}
          />
        </div>
      )}
    </div>
  );
};
