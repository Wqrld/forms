import { Button, Input } from "@gouvfr-lasuite/ui-components";
import { FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  HIDDEN_FIELDS_MAX,
  isValidKey,
} from "@/features/respond/utils/prefill";

type Props = {
  value: string[];
  disabled: boolean;
  /** Respond URL of the form, for the example. */
  url: string;
  onChange: (next: string[]) => void;
};

/** Tag-style list of the hidden fields (values read from `?h.<key>=` and stored per response). */
export const HiddenFieldsEditor = ({
  value,
  disabled,
  url,
  onChange,
}: Props) => {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const [error, setError] = useState<string>();

  const add = (event: FormEvent) => {
    event.preventDefault();
    const key = text.trim();
    if (!key) {
      return;
    }
    if (!isValidKey(key)) {
      setError(t("settings.hidden.errors.invalid"));
    } else if (value.includes(key)) {
      setError(t("settings.hidden.errors.duplicate"));
    } else if (value.length >= HIDDEN_FIELDS_MAX) {
      setError(t("settings.hidden.errors.max", { count: HIDDEN_FIELDS_MAX }));
    } else {
      onChange([...value, key]);
      setText("");
      setError(undefined);
    }
  };

  return (
    <div className="forms__settings__hidden">
      <div className="forms__settings__row-text">
        <b>{t("settings.hidden.title")}</b>
        <span>{t("settings.hidden.help")}</span>
      </div>
      {value.length > 0 && (
        <ul
          className="forms__settings__tags"
          aria-label={t("settings.hidden.title")}
        >
          {value.map((key) => (
            <li key={key} className="forms__settings__tag">
              <code>{key}</code>
              {!disabled && (
                <button
                  type="button"
                  className="forms__settings__tag-remove"
                  aria-label={t("settings.hidden.remove", { key })}
                  onClick={() => onChange(value.filter((k) => k !== key))}
                >
                  <span className="material-icons" aria-hidden="true">
                    close
                  </span>
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {!disabled && (
        <form className="forms__settings__hidden-add" onSubmit={add}>
          <Input
            label={t("settings.hidden.add_label")}
            value={text}
            maxLength={64}
            state={error ? "error" : undefined}
            text={error}
            onChange={(event) => {
              setText(event.target.value);
              setError(undefined);
            }}
          />
          <Button type="submit" variant="secondary" color="neutral">
            {t("settings.hidden.add")}
          </Button>
        </form>
      )}
      <p className="forms__settings__hint">
        {t("settings.hidden.example")}{" "}
        <code>{`${url}?h.${value[0] ?? "source"}=newsletter`}</code>
      </p>
    </div>
  );
};
