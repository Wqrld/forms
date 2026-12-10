import { Switch } from "@gouvfr-lasuite/ui-components";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutationSetSubscription, useSubscription } from "../api/hooks";
import { NotificationMode } from "../api/types";

const MODES: NotificationMode[] = ["each", "daily_digest", "off"];

/** Bell of the top bar: how the current user is emailed about new responses. */
export const NotificationsMenu = ({ formId }: { formId: string }) => {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const { data } = useSubscription(formId);
  const save = useMutationSetSubscription(formId);
  const mode = data?.mode ?? "off";
  const includeAnswers = data?.include_answers ?? true;

  useEffect(() => {
    if (!open) {
      return;
    }
    const onPointer = (event: MouseEvent) => {
      if (!ref.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const update = (
    patch: Partial<{ mode: NotificationMode; include_answers: boolean }>,
  ) => save.mutate({ mode, include_answers: includeAnswers, ...patch });

  return (
    <div className="forms__notif" ref={ref}>
      <button
        type="button"
        className="forms__notif__button"
        aria-label={t("notifications.button")}
        title={t("notifications.button")}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <span className="material-icons" aria-hidden="true">
          {mode === "off" ? "notifications_none" : "notifications_active"}
        </span>
      </button>
      {open && (
        <div
          className="forms__notif__pop"
          role="dialog"
          aria-label={t("notifications.title")}
        >
          <b>{t("notifications.title")}</b>
          {MODES.map((value) => (
            <label key={value} className="forms__notif__radio">
              <input
                type="radio"
                name="notification-mode"
                checked={mode === value}
                onChange={() => update({ mode: value })}
              />
              <span>
                {t(`notifications.mode.${value}`)}
                {(value === "each" || value === "daily_digest") && (
                  <small>{t(`notifications.mode.${value}_help`)}</small>
                )}
              </span>
            </label>
          ))}
          <Switch
            label={t("notifications.include_answers")}
            labelSide="left"
            fullWidth
            checked={includeAnswers}
            onChange={(event) =>
              update({ include_answers: event.target.checked })
            }
          />
        </div>
      )}
    </div>
  );
};
