import { Button } from "@gouvfr-lasuite/ui-components";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Question, QuestionConfig } from "@/features/forms/api/types";
import {
  getOptions,
  insertOptions,
  normalizeChoiceConfig,
  splitPastedOptions,
} from "../utils/questions";

/** Option input to focus after the next render; `select` selects its text, else caret at end. */
type FocusTarget = { id: string; select: boolean };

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
  const [focusTarget, setFocusTarget] = useState<FocusTarget | null>(null);
  const otherRemoveRef = useRef<HTMLButtonElement & HTMLAnchorElement>(null);
  const [focusOther, setFocusOther] = useState(false);
  useEffect(() => {
    if (focusOther && question.config.allow_other === true) {
      otherRemoveRef.current?.focus();
      setFocusOther(false);
    }
  }, [focusOther, question.config.allow_other]);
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

  /** Adds an option after `index` (default: at the end), its default label selected. */
  const add = (index = options.length - 1) => {
    const next = insertOptions(options, index, [
      t("editor.option_n", { n: options.length + 1 }),
    ]);
    setFocusTarget({ id: next.ids[0], select: true });
    commit(next.options);
  };

  /** Removes the option at `index` and puts the caret at the end of its neighbour. */
  const removeAt = (index: number) => {
    const neighbour = options[index - 1] ?? options[index + 1];
    if (neighbour) {
      setFocusTarget({ id: neighbour.id, select: false });
    }
    commit(options.filter((_, i) => i !== index));
  };

  /** A paste of several lines fills this option with the first and adds the rest below. */
  const paste = (
    index: number,
    input: HTMLInputElement,
    text: string,
  ): boolean => {
    const lines = splitPastedOptions(text);
    if (!lines) {
      return false;
    }
    const value = input.value;
    const start = input.selectionStart ?? value.length;
    const end = input.selectionEnd ?? value.length;
    const first = (value.slice(0, start) + lines[0] + value.slice(end)).slice(
      0,
      500,
    );
    const next = insertOptions(
      options.map((o, i) => (i === index ? { ...o, label: first } : o)),
      index,
      lines.slice(1).map((line) => line.slice(0, 500)),
    );
    setFocusTarget({ id: next.ids[next.ids.length - 1], select: false });
    commit(next.options);
    return true;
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
              if (el && focusTarget?.id === option.id) {
                el.focus();
                if (focusTarget.select) {
                  el.select();
                } else {
                  el.setSelectionRange(el.value.length, el.value.length);
                }
                setFocusTarget(null);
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
              if (event.key === "Enter" && !event.altKey) {
                event.preventDefault();
                add(index);
              } else if (
                event.key === "Backspace" &&
                option.label === "" &&
                options.length > 1
              ) {
                event.preventDefault();
                removeAt(index);
              }
            }}
            onPaste={(event) => {
              if (
                paste(
                  index,
                  event.currentTarget,
                  event.clipboardData.getData("text"),
                )
              ) {
                event.preventDefault();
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
            onClick={() => removeAt(index)}
          />
        </div>
      ))}
      <div className="forms__choice-editor__row">
        {markClass !== "none" && (
          <span
            className={`forms__preview-mark forms__preview-mark--${markClass}`}
          />
        )}
        <Button variant="tertiary" size="small" onClick={() => add()}>
          {t("editor.add_option")}
        </Button>
        {question.type !== "dropdown" &&
          question.config.allow_other !== true && (
            <>
              <span className="forms__choice-editor__or">{t("editor.or")}</span>
              <Button
                variant="tertiary"
                size="small"
                onClick={() => {
                  setFocusOther(true);
                  onChange({ ...question.config, allow_other: true });
                }}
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
            ref={otherRemoveRef}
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
