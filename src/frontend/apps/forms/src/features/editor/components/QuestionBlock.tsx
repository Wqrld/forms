import { Button } from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { DragEvent, useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import {
  Question,
  QuestionConfig,
  QuestionInput,
  QuestionType,
} from "@/features/forms/api/types";
import { AutoTextarea } from "./AutoTextarea";
import { BlockActions, BlockMenu } from "./BlockMenu";
import { ChoiceEditor } from "./ChoiceEditor";
import { QuestionPreview, scaleSteps } from "./QuestionPreview";
import { TypePicker } from "./TypePicker";
import { isChoiceType } from "../utils/questions";

export type DragProps = {
  isDragOver: boolean;
  /** The drop slot is just below this (last) block. */
  isDragOverEnd: boolean;
  onDragStart: (event: DragEvent<HTMLElement>) => void;
  onDragEnd: () => void;
  onDragOver: (event: DragEvent<HTMLElement>) => void;
  onDrop: (event: DragEvent<HTMLElement>) => void;
};

type Props = {
  question: Question;
  number?: number;
  active: boolean;
  /** Put the cursor in the title (the question was just added). */
  focusTitle: boolean;
  onTitleFocused: () => void;
  /** Selecting an empty question focuses its title (not when selected with the arrow keys). */
  autoFocusTitle: boolean;
  readOnly: boolean;
  actions: BlockActions;
  drag: DragProps;
  onSelect: () => void;
  onEdit: (patch: QuestionInput, immediate?: boolean) => void;
  /** Why the last save of this question was refused (kept locally, retried on edit). */
  saveError?: string;
  onAddAfter: (type: QuestionType) => void;
};

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

/** Labels of a linear scale, editable inline on the active block. */
const ScaleEditor = ({
  config,
  onChange,
}: {
  config: QuestionConfig;
  onChange: (config: QuestionConfig) => void;
}) => {
  const { t } = useTranslation();
  const label = (key: "min_label" | "max_label") => (
    <input
      className="forms__choice-editor__input forms__scale-input"
      value={typeof config[key] === "string" ? (config[key] as string) : ""}
      maxLength={100}
      placeholder={t(`editor.scale.${key}`)}
      aria-label={t(`editor.scale.${key}`)}
      onChange={(event) => onChange({ ...config, [key]: event.target.value })}
    />
  );
  return (
    <div className="forms__preview-scale forms__preview-scale--edit">
      {label("min_label")}
      {scaleSteps(config).map((step) => (
        <div key={step} className="forms__preview-scale__step">
          {step}
          <span className="forms__preview-mark forms__preview-mark--radio" />
        </div>
      ))}
      {label("max_label")}
    </div>
  );
};

/** One question of the document: respondent-like preview, inline editing when active. */
export const QuestionBlock = ({
  question,
  number,
  active,
  focusTitle,
  onTitleFocused,
  autoFocusTitle,
  readOnly,
  saveError,
  actions,
  drag,
  onSelect,
  onEdit,
  onAddAfter,
}: Props) => {
  const { t } = useTranslation();
  const editing = active && !readOnly;
  const isBlock = question.type === "text_block";

  const setConfig = (config: QuestionConfig) => onEdit({ config });

  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!focusTitle || !editing) {
      return;
    }
    const title = ref.current?.querySelector<HTMLTextAreaElement>(
      "textarea.forms__block__title",
    );
    title?.focus({ preventScroll: true });
    ref.current?.scrollIntoView({ block: "nearest" });
    onTitleFocused();
  }, [focusTitle, editing, onTitleFocused]);

  // Selecting an empty question puts the cursor in its title, so typing can start at once.
  // Selecting a question by clicking its title selects the whole title, ready to be replaced.
  // Any other click on a filled question is left alone: it may have aimed at an option.
  const titleRef = useRef(question.title);
  titleRef.current = question.title;
  const titleClicked = useRef(false);
  const autoFocusRef = useRef(autoFocusTitle);
  autoFocusRef.current = autoFocusTitle;
  useEffect(() => {
    const clicked = titleClicked.current;
    titleClicked.current = false;
    if (
      !editing ||
      (!clicked && (titleRef.current !== "" || !autoFocusRef.current)) ||
      ref.current?.contains(document.activeElement)
    ) {
      return;
    }
    const title = ref.current?.querySelector<HTMLTextAreaElement>(
      "textarea.forms__block__title",
    );
    title?.focus({ preventScroll: true });
    title?.select();
  }, [editing]);

  return (
    <div
      ref={ref}
      className={clsx("forms__block", {
        "forms__block--active": active,
        "forms__block--drag-over": drag.isDragOver,
        "forms__block--drag-over-end": drag.isDragOverEnd,
      })}
      data-question-id={question.id}
      onClick={onSelect}
      onDragOver={drag.onDragOver}
      onDrop={drag.onDrop}
    >
      {!readOnly && (
        <div className="forms__block__gutter">
          <TypePicker onPick={onAddAfter}>
            {({ toggle }) => (
              <Button
                variant="tertiary"
                color="neutral"
                size="small"
                aria-label={t("editor.add_below")}
                title={t("editor.add_below")}
                icon={<Icon name="add" />}
                onClick={(event) => {
                  event.stopPropagation();
                  toggle();
                }}
              />
            )}
          </TypePicker>
          <span
            className="forms__block__handle"
            draggable
            title={t("editor.drag")}
            aria-label={t("editor.drag")}
            onDragStart={drag.onDragStart}
            onDragEnd={drag.onDragEnd}
          >
            <Icon name="drag_indicator" />
          </span>
        </div>
      )}

      <div className="forms__block__body">
        <div
          className={clsx("forms__block__head", {
            "forms__block__head--heading": isBlock,
          })}
        >
          {number !== undefined && (
            <span className="forms__block__num">{number}.</span>
          )}
          {editing ? (
            <AutoTextarea
              className="forms__block__title forms__block__title--input"
              value={question.title}
              placeholder={
                isBlock
                  ? t("editor.title_placeholder")
                  : t("editor.question_placeholder")
              }
              aria-label={t("editor.question_title")}
              maxLength={5000}
              onChange={(event) => onEdit({ title: event.target.value })}
            />
          ) : (
            <span
              className="forms__block__title"
              onClick={() => {
                titleClicked.current = !readOnly;
              }}
            >
              {question.title ||
                (isBlock
                  ? t("editor.title_placeholder")
                  : t("editor.untitled_question"))}
              {question.required && (
                <>
                  <span className="forms__block__req" aria-hidden="true">
                    *
                  </span>
                  <span className="forms__block__req-label">
                    {t("editor.panel.required")}
                  </span>
                </>
              )}
            </span>
          )}
        </div>

        {editing ? (
          <AutoTextarea
            className="forms__block__desc forms__block__desc--input"
            value={question.description}
            placeholder={t("editor.description_placeholder")}
            aria-label={t("editor.question_description")}
            onChange={(event) => onEdit({ description: event.target.value })}
          />
        ) : (
          question.description && (
            <div className="forms__block__desc">{question.description}</div>
          )
        )}

        {!isBlock && (
          <div className="forms__block__answer">
            {editing && isChoiceType(question.type) ? (
              <ChoiceEditor question={question} onChange={setConfig} />
            ) : editing && question.type === "linear_scale" ? (
              <ScaleEditor config={question.config} onChange={setConfig} />
            ) : (
              <QuestionPreview question={question} />
            )}
          </div>
        )}

        {saveError && (
          <p className="forms__block__error" role="alert">
            {saveError}
          </p>
        )}

        {editing && (
          <div className="forms__block__footer">
            {!isBlock && (
              <label className="forms__block__required">
                <input
                  type="checkbox"
                  checked={question.required}
                  onChange={(event) =>
                    onEdit({ required: event.target.checked }, true)
                  }
                />
                {t("editor.panel.required")}
              </label>
            )}
            <BlockMenu actions={actions} />
          </div>
        )}
      </div>
    </div>
  );
};
