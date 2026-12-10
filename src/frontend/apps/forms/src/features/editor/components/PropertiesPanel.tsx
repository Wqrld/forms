import { Button, Input, Select, Switch } from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { FormStatusBadge } from "@/features/forms-explorer/components/FormStatusBadge";
import {
  Form,
  Question,
  QuestionInput,
  QuestionType,
} from "@/features/forms/api/types";
import { useDebouncedField } from "../hooks/useDebouncedField";
import { isValidKey } from "@/features/respond/utils/prefill";
import { BlockActions } from "./BlockMenu";
import {
  isChoiceType,
  getOptions,
  normalizeChoiceConfig,
  QUESTION_TYPES,
} from "../utils/questions";

type Props = {
  form: Form;
  question: Question | null;
  number?: number;
  readOnly: boolean;
  /** Refused key of the question: `key_taken` or `invalid_key`. */
  keyError?: string;
  actions: BlockActions | null;
  onEdit: (patch: QuestionInput, immediate?: boolean) => void;
  onChangeType: (type: QuestionType) => void;
  onClose: () => void;
};

/** Number field → number, empty → null. */
const toNumber = (value: string): number | null => {
  if (value.trim() === "") {
    return null;
  }
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
};

const NumberInput = ({
  label,
  value,
  min,
  step,
  disabled,
  onChange,
}: {
  label: string;
  value: unknown;
  min?: number;
  /** Granularity of the native spinner (`"any"` for decimals). */
  step?: number | "any";
  disabled?: boolean;
  onChange: (value: number | null) => void;
}) => (
  <Input
    type="number"
    label={label}
    min={min}
    step={step}
    disabled={disabled}
    fullWidth
    value={typeof value === "number" ? String(value) : ""}
    onChange={(event) => onChange(toNumber(event.target.value))}
  />
);

const ValidationSettings = ({
  question,
  disabled,
  onEdit,
}: {
  question: Question;
  disabled: boolean;
  onEdit: Props["onEdit"];
}) => {
  const { t } = useTranslation();
  const rule = question.validation;
  const kind = rule ? String(rule.kind) : "none";
  const kinds = ["none", "length", "email", "url", "number"];
  const hasBounds = kind === "length" || kind === "number";

  const setBound = (key: "min" | "max", value: number | null) => {
    const next: Record<string, unknown> = { ...rule, [key]: value };
    if (value === null) {
      delete next[key];
    }
    onEdit({ validation: next });
  };

  return (
    <>
      <Select
        clearable={false}
        label={t("editor.panel.validation")}
        fullWidth
        disabled={disabled}
        value={kind}
        options={kinds.map((k) => ({
          value: k,
          label: t(`editor.validation.${k}`),
        }))}
        onChange={(event) => {
          const next = String(event.target.value);
          onEdit({ validation: next === "none" ? null : { kind: next } }, true);
        }}
      />
      {hasBounds && (
        <div className="forms__panel__pair">
          <NumberInput
            label={t("editor.panel.min")}
            value={rule?.min}
            min={kind === "length" ? 0 : undefined}
            disabled={disabled}
            onChange={(v) => setBound("min", v)}
          />
          <NumberInput
            label={t("editor.panel.max")}
            value={rule?.max}
            min={kind === "length" ? 1 : undefined}
            disabled={disabled}
            onChange={(v) => setBound("max", v)}
          />
        </div>
      )}
    </>
  );
};

/** Key of a question (pre-filled links, exports): saved when valid, errors shown inline. */
const KeyField = ({
  question,
  disabled,
  serverError,
  onEdit,
}: {
  question: Question;
  disabled: boolean;
  serverError?: string;
  onEdit: Props["onEdit"];
}) => {
  const { t } = useTranslation();
  const [localError, setLocalError] = useState<string>();
  const [text, change, flush] = useDebouncedField(
    question.key ?? "",
    (value) => {
      const key = value.trim();
      if (key !== "" && !isValidKey(key)) {
        setLocalError("invalid_key");
        return;
      }
      setLocalError(undefined);
      onEdit({ key: key || null }, true);
    },
  );
  const error = localError ?? serverError;
  return (
    <Input
      label={t("editor.panel.key")}
      labelDescription={t("editor.panel.key_help")}
      fullWidth
      disabled={disabled}
      value={text}
      maxLength={64}
      state={error ? "error" : undefined}
      text={error ? t(`editor.panel.key_errors.${error}`) : undefined}
      onChange={(event) => {
        setLocalError(undefined);
        change(event.target.value);
      }}
      onBlur={flush}
    />
  );
};

/** Right panel: settings of the selected question, or form information. */
export const PropertiesPanel = ({
  form,
  question,
  number,
  readOnly,
  keyError,
  actions,
  onEdit,
  onChangeType,
  onClose,
}: Props) => {
  const { t } = useTranslation();

  if (!question) {
    return (
      <aside className="forms__panel" aria-label={t("editor.panel.form")}>
        <h2 className="forms__panel__title">{t("editor.panel.form")}</h2>
        <div className="forms__panel__info">
          <span>{t("editor.panel.status")}</span>
          <FormStatusBadge form={form} />
        </div>
        <div className="forms__panel__info">
          <span>{t("editor.panel.responses")}</span>
          <b>{form.response_count}</b>
        </div>
        <div className="forms__panel__info">
          <span>{t("editor.panel.reach")}</span>
          {t(`editor.reach.${form.response_reach}`)}
        </div>
        <p className="forms__panel__hint">{t("editor.panel.select_hint")}</p>
      </aside>
    );
  }

  const { config } = question;
  const isBlock = question.type === "text_block";
  const setConfig = (patch: Record<string, unknown>) =>
    onEdit({
      config: normalizeChoiceConfig(question.type, { ...config, ...patch }),
    });

  return (
    <aside className="forms__panel" aria-label={t("editor.panel.question")}>
      <div className="forms__panel__head">
        <h2 className="forms__panel__title">
          {number !== undefined
            ? t("editor.panel.question_n", { n: number })
            : t("editor.panel.question")}
        </h2>
        <Button
          variant="tertiary"
          color="neutral"
          size="small"
          aria-label={t("editor.panel.close")}
          icon={
            <span className="material-icons" aria-hidden="true">
              close
            </span>
          }
          onClick={onClose}
        />
      </div>

      <Select
        clearable={false}
        label={t("editor.panel.type")}
        fullWidth
        disabled={readOnly}
        value={question.type}
        options={QUESTION_TYPES.map(({ type }) => ({
          value: type,
          label: t(`editor.types.${type}`),
        }))}
        onChange={(event) =>
          onChangeType(String(event.target.value) as QuestionType)
        }
      />

      {!isBlock && (
        <Switch
          label={t("editor.panel.required")}
          labelSide="left"
          fullWidth
          disabled={readOnly}
          checked={question.required}
          onChange={(event) => onEdit({ required: event.target.checked }, true)}
        />
      )}

      {!isBlock && (
        <KeyField
          key={question.id}
          question={question}
          disabled={readOnly}
          serverError={keyError}
          onEdit={onEdit}
        />
      )}

      {question.type === "short_text" && (
        <ValidationSettings
          question={question}
          disabled={readOnly}
          onEdit={onEdit}
        />
      )}

      {question.type === "long_text" && (
        <NumberInput
          label={t("editor.panel.max_length")}
          value={config.max_length}
          min={1}
          disabled={readOnly}
          onChange={(v) => setConfig({ max_length: v })}
        />
      )}

      {question.type === "number" && (
        <>
          <div className="forms__panel__pair">
            <NumberInput
              label={t("editor.panel.min")}
              value={config.min}
              step="any"
              disabled={readOnly}
              onChange={(v) => setConfig({ min: v })}
            />
            <NumberInput
              label={t("editor.panel.max")}
              value={config.max}
              step="any"
              disabled={readOnly}
              onChange={(v) => setConfig({ max: v })}
            />
          </div>
          <div className="forms__panel__pair">
            <NumberInput
              label={t("editor.panel.step")}
              value={config.step}
              step="any"
              disabled={readOnly}
              onChange={(v) =>
                setConfig({ step: v !== null && v > 0 ? v : null })
              }
            />
            <NumberInput
              label={t("editor.panel.decimals")}
              value={config.decimals}
              min={0}
              disabled={readOnly}
              onChange={(v) =>
                setConfig({
                  decimals:
                    v !== null && v >= 0 ? Math.min(Math.round(v), 10) : null,
                })
              }
            />
          </div>
        </>
      )}

      {question.type === "rating" && (
        <Select
          clearable={false}
          label={t("editor.panel.rating_max")}
          fullWidth
          disabled={readOnly}
          value={String(typeof config.max === "number" ? config.max : 5)}
          options={Array.from({ length: 8 }, (_, i) => String(i + 3)).map(
            (v) => ({ value: v, label: v }),
          )}
          onChange={(event) =>
            onEdit(
              { config: { ...config, max: Number(event.target.value) } },
              true,
            )
          }
        />
      )}

      {question.type === "time" && (
        <div className="forms__panel__pair">
          <Input
            type="time"
            label={t("editor.panel.earliest")}
            fullWidth
            disabled={readOnly}
            value={typeof config.min === "string" ? config.min : ""}
            onChange={(event) => setConfig({ min: event.target.value || null })}
          />
          <Input
            type="time"
            label={t("editor.panel.latest")}
            fullWidth
            disabled={readOnly}
            value={typeof config.max === "string" ? config.max : ""}
            onChange={(event) => setConfig({ max: event.target.value || null })}
          />
        </div>
      )}

      {(question.type === "single_choice" ||
        question.type === "multiple_choice") && (
        <Switch
          label={t("editor.panel.allow_other")}
          labelSide="left"
          fullWidth
          disabled={readOnly}
          checked={config.allow_other === true}
          onChange={(event) =>
            onEdit(
              { config: { ...config, allow_other: event.target.checked } },
              true,
            )
          }
        />
      )}

      {question.type === "multiple_choice" && (
        <div className="forms__panel__pair">
          <NumberInput
            label={t("editor.panel.min_selected")}
            value={config.min_selected}
            min={1}
            disabled={readOnly}
            onChange={(v) => setConfig({ min_selected: v })}
          />
          <NumberInput
            label={t("editor.panel.max_selected")}
            value={config.max_selected}
            min={1}
            disabled={readOnly}
            onChange={(v) => setConfig({ max_selected: v })}
          />
        </div>
      )}

      {isChoiceType(question.type) && (
        <p className="forms__panel__hint">
          {t("editor.panel.options_count", {
            count: getOptions(config).length,
          })}
        </p>
      )}

      {question.type === "linear_scale" && (
        <div className="forms__panel__pair">
          <Select
            clearable={false}
            label={t("editor.panel.from")}
            fullWidth
            disabled={readOnly}
            value={String(typeof config.min === "number" ? config.min : 1)}
            options={["0", "1"].map((v) => ({ value: v, label: v }))}
            onChange={(event) =>
              onEdit(
                { config: { ...config, min: Number(event.target.value) } },
                true,
              )
            }
          />
          <Select
            clearable={false}
            label={t("editor.panel.to")}
            fullWidth
            disabled={readOnly}
            value={String(typeof config.max === "number" ? config.max : 5)}
            options={Array.from({ length: 9 }, (_, i) => String(i + 2)).map(
              (v) => ({
                value: v,
                label: v,
              }),
            )}
            onChange={(event) =>
              onEdit(
                { config: { ...config, max: Number(event.target.value) } },
                true,
              )
            }
          />
        </div>
      )}

      {actions && !readOnly && (
        <div className="forms__panel__actions">
          <Button
            variant="tertiary"
            size="small"
            disabled={!actions.onMoveUp}
            onClick={actions.onMoveUp}
            icon={
              <span className="material-icons" aria-hidden="true">
                arrow_upward
              </span>
            }
          >
            {t("editor.actions.move_up")}
          </Button>
          <Button
            variant="tertiary"
            size="small"
            disabled={!actions.onMoveDown}
            onClick={actions.onMoveDown}
            icon={
              <span className="material-icons" aria-hidden="true">
                arrow_downward
              </span>
            }
          >
            {t("editor.actions.move_down")}
          </Button>
          <Button
            variant="tertiary"
            size="small"
            onClick={actions.onDuplicate}
            icon={
              <span className="material-icons" aria-hidden="true">
                content_copy
              </span>
            }
          >
            {t("editor.actions.duplicate")}
          </Button>
          <Button
            variant="tertiary"
            color="error"
            size="small"
            onClick={actions.onDelete}
            icon={
              <span className="material-icons" aria-hidden="true">
                delete
              </span>
            }
          >
            {t("editor.actions.delete")}
          </Button>
        </div>
      )}
    </aside>
  );
};
