import { Input, Select, Switch, TextArea } from "@gouvfr-lasuite/ui-components";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useDraftConflictHandler } from "@/features/editor/hooks/useQuestionDrafts";
import { useDebouncedField } from "@/features/editor/hooks/useDebouncedField";
import {
  useMutationToggleAccepting,
  useMutationUpdateForm,
} from "@/features/forms/api/hooks";
import { Form, FormPatch, ResponseReach } from "@/features/forms/api/types";
import {
  browserTimeZone,
  fromLocalInput,
  isLimitedByRules,
  statusText,
  toLocalInput,
} from "@/features/forms/utils/responseState";
import { respondUrl } from "@/features/send/utils";
import { HiddenFieldsEditor } from "./HiddenFieldsEditor";
import {
  CollectEmail,
  SendCopy,
  Settings,
  canSendCopy,
  limitIsBestEffort,
  readSettings,
  settingsPatch,
} from "../utils/settingsRules";

const REACHES: ResponseReach[] = ["public", "authenticated", "restricted"];
const COLLECT: CollectEmail[] = ["none", "verified", "input"];
const COPIES: SendCopy[] = ["off", "opt_in", "always"];

const Row = ({
  title,
  help,
  children,
}: {
  title: string;
  help?: string;
  children: React.ReactNode;
}) => (
  <div className="forms__settings__row">
    <div className="forms__settings__row-text">
      <b>{title}</b>
      {help && <span>{help}</span>}
    </div>
    <div className="forms__settings__row-control">{children}</div>
  </div>
);

const TextSetting = ({
  label,
  help,
  value,
  disabled,
  rows = 2,
  onSave,
}: {
  label: string;
  help?: string;
  value: string;
  disabled: boolean;
  rows?: number;
  onSave: (value: string) => void;
}) => {
  const [text, change, flush] = useDebouncedField(value, onSave);
  return (
    <TextArea
      label={label}
      labelDescription={help}
      fullWidth
      rows={rows}
      disabled={disabled}
      value={text}
      onChange={(event) => change(event.target.value)}
      onBlur={flush}
    />
  );
};

const DEFAULT_LIMIT = 100;

/** A date-time in the user's time zone, saved when the field is left (or a date is picked). */
const DateTimeSetting = ({
  label,
  help,
  value,
  disabled,
  clearLabel,
  onSave,
}: {
  label: string;
  help: string;
  value: string | null;
  disabled: boolean;
  clearLabel: string;
  onSave: (iso: string | null) => void;
}) => {
  const server = toLocalInput(value);
  const [text, setText] = useState(server);
  // Follow the server value (after a save or a refresh) unless the field is being edited.
  useEffect(() => setText(server), [server]);
  const commit = (next: string) => {
    if (next !== server) {
      onSave(fromLocalInput(next));
    }
  };
  return (
    <Row title={label} help={help}>
      <div className="forms__settings__datetime">
        <Input
          type="datetime-local"
          label={label}
          hideLabel
          disabled={disabled}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onBlur={() => commit(text)}
        />
        {server && !disabled && (
          <button
            type="button"
            className="forms__settings__clear"
            onClick={() => onSave(null)}
          >
            {clearLabel}
          </button>
        )}
      </div>
    </Row>
  );
};

/** The number of responses after which the form closes by itself. */
const LimitCountField = ({
  value,
  label,
  disabled,
  onSave,
}: {
  value: number;
  label: string;
  disabled: boolean;
  onSave: (value: number) => void;
}) => {
  const [text, change, flush] = useDebouncedField(String(value), (next) => {
    const count = Math.floor(Number(next));
    if (count >= 1 && count !== value) {
      onSave(count);
    }
  });
  return (
    <Input
      type="number"
      min={1}
      step={1}
      label={label}
      hideLabel
      disabled={disabled}
      value={text}
      onChange={(event) => change(event.target.value)}
      onBlur={flush}
    />
  );
};

export const SettingsPage = ({ form }: { form: Form }) => {
  const { t, i18n } = useTranslation();
  const update = useMutationUpdateForm();
  const toggle = useMutationToggleAccepting();
  const onConflict = useDraftConflictHandler(form.id);
  const settings = readSettings(form.settings);
  const readOnly = !form.abilities.update;
  const isPublished = form.status !== "draft" && form.current_version !== null;

  // Other errors are toasted by the global mutation handler: no second toast here.
  const onErrorNoConflictToast = onConflict;

  const setSettings = (change: Partial<Settings>) =>
    update.mutate(
      { id: form.id, settings: settingsPatch(settings, change) },
      { onError: onErrorNoConflictToast },
    );
  // The schedule and the limit are live: saved at once, outside of the draft.
  const setLive = (patch: FormPatch) =>
    update.mutate({ id: form.id, ...patch });
  const setReach = (response_reach: ResponseReach) =>
    update.mutate(
      { id: form.id, response_reach },
      { onError: onErrorNoConflictToast },
    );

  return (
    <div className="forms__settings">
      {readOnly && (
        <p className="forms__settings__hint" role="status">
          {t("settings.read_only")}
        </p>
      )}
      {isPublished && !readOnly && (
        <p className="forms__settings__hint" role="status">
          {t("settings.publish_hint")}
        </p>
      )}

      <section className="forms__settings__card">
        <h3>{t("settings.responses.title")}</h3>
        <fieldset className="forms__settings__radios" disabled={readOnly}>
          <legend>
            <b>{t("settings.responses.reach")}</b>
            <span>{t("settings.responses.reach_help")}</span>
          </legend>
          {REACHES.map((reach) => (
            <label key={reach} className="forms__settings__radio">
              <input
                type="radio"
                name="response_reach"
                value={reach}
                checked={form.response_reach === reach}
                onChange={() => setReach(reach)}
              />
              <span>
                {t(`settings.responses.reaches.${reach}`)}
                <small>{t(`settings.responses.reaches.${reach}_help`)}</small>
              </span>
            </label>
          ))}
        </fieldset>
        <hr className="forms__settings__sep" />
        <Row
          title={t("settings.responses.collect_email")}
          help={t(`settings.responses.collect_help.${settings.collect_email}`)}
        >
          <Select
            clearable={false}
            label={t("settings.responses.collect_email")}
            hideLabel
            disabled={readOnly}
            value={settings.collect_email}
            options={COLLECT.map((value) => ({
              value,
              label: t(`settings.responses.collect.${value}`),
            }))}
            onChange={(event) =>
              setSettings({
                collect_email: String(event.target.value) as CollectEmail,
              })
            }
          />
        </Row>
        <Row
          title={t("settings.responses.copy")}
          help={
            canSendCopy(settings)
              ? t("settings.responses.copy_help")
              : t("settings.responses.copy_needs_verified")
          }
        >
          <Select
            clearable={false}
            label={t("settings.responses.copy")}
            hideLabel
            disabled={readOnly || !canSendCopy(settings)}
            value={settings.send_respondent_copy}
            options={COPIES.map((value) => ({
              value,
              label: t(`settings.responses.copies.${value}`),
            }))}
            onChange={(event) =>
              setSettings({
                send_respondent_copy: String(event.target.value) as SendCopy,
              })
            }
          />
        </Row>
        <Row
          title={t("settings.responses.limit_one")}
          help={
            limitIsBestEffort(form.response_reach, settings)
              ? t("settings.responses.limit_one_best_effort")
              : t("settings.responses.limit_one_help")
          }
        >
          <Switch
            label={t("settings.responses.limit_one")}
            disabled={readOnly}
            checked={settings.limit_one_response}
            onChange={(event) =>
              setSettings({ limit_one_response: event.target.checked })
            }
          />
        </Row>
        <hr className="forms__settings__sep" />
        <HiddenFieldsEditor
          value={settings.hidden_fields}
          disabled={readOnly}
          url={respondUrl(window.location.origin, form.slug)}
          onChange={(hidden_fields) => setSettings({ hidden_fields })}
        />
      </section>

      <section className="forms__settings__card">
        <h3>{t("settings.availability.title")}</h3>
        <Row
          title={t("settings.availability.accepting")}
          help={
            isPublished
              ? t("settings.availability.accepting_help")
              : t("settings.availability.accepting_draft")
          }
        >
          <Switch
            label={t("settings.availability.accepting")}
            disabled={
              !form.abilities.toggle_accepting ||
              !isPublished ||
              toggle.isPending
            }
            checked={form.accepting_responses}
            onChange={(event) =>
              toggle.mutate({ id: form.id, accepting: event.target.checked })
            }
          />
        </Row>
        <hr className="forms__settings__sep" />
        <DateTimeSetting
          label={t("settings.availability.schedule_opens")}
          help={t("settings.availability.schedule_opens_help")}
          value={form.opens_at}
          disabled={readOnly}
          clearLabel={t("settings.availability.schedule_clear")}
          onSave={(opens_at) => setLive({ opens_at })}
        />
        <DateTimeSetting
          label={t("settings.availability.schedule_closes")}
          help={t("settings.availability.schedule_closes_help")}
          value={form.closes_at}
          disabled={readOnly}
          clearLabel={t("settings.availability.schedule_clear")}
          onSave={(closes_at) => setLive({ closes_at })}
        />
        <p className="forms__settings__note">
          {t("settings.availability.schedule_timezone", {
            timezone: browserTimeZone(),
          })}
        </p>
        <Row
          title={t("settings.availability.limit")}
          help={t("settings.availability.limit_help")}
        >
          <div className="forms__settings__limit">
            {form.max_responses !== null && (
              <LimitCountField
                value={form.max_responses}
                label={t("settings.availability.limit_count")}
                disabled={readOnly}
                onSave={(max_responses) => setLive({ max_responses })}
              />
            )}
            <Switch
              label={t("settings.availability.limit")}
              disabled={readOnly}
              checked={form.max_responses !== null}
              onChange={(event) =>
                setLive({
                  max_responses: event.target.checked
                    ? Math.max(DEFAULT_LIMIT, form.response_count)
                    : null,
                })
              }
            />
          </div>
        </Row>
        {isPublished && isLimitedByRules(form) && (
          <p className="forms__settings__note" role="status">
            {t("settings.availability.state_now", {
              state: statusText(form, t, i18n.language),
            })}
          </p>
        )}
        <hr className="forms__settings__sep" />
        <TextSetting
          label={t("settings.availability.closed_message")}
          help={t("settings.availability.closed_message_help")}
          value={settings.closed_message}
          disabled={readOnly}
          onSave={(closed_message) => setSettings({ closed_message })}
        />
      </section>

      <section className="forms__settings__card">
        <h3>{t("settings.presentation.title")}</h3>
        <TextSetting
          label={t("settings.presentation.confirmation_message")}
          value={settings.confirmation_message}
          disabled={readOnly}
          onSave={(confirmation_message) =>
            setSettings({ confirmation_message })
          }
        />
        <Row title={t("settings.presentation.submit_another")}>
          <Switch
            label={t("settings.presentation.submit_another")}
            disabled={readOnly}
            checked={settings.allow_submit_another}
            onChange={(event) =>
              setSettings({ allow_submit_another: event.target.checked })
            }
          />
        </Row>
      </section>

      <section className="forms__settings__card">
        <h3>{t("settings.privacy.title")}</h3>
        <TextSetting
          label={t("settings.privacy.notice")}
          help={t("settings.privacy.notice_help")}
          value={settings.privacy_notice}
          disabled={readOnly}
          rows={3}
          onSave={(privacy_notice) => setSettings({ privacy_notice })}
        />
      </section>
    </div>
  );
};
