import { Badge, Button } from "@gouvfr-lasuite/ui-components";
import { useIsMutating } from "@tanstack/react-query";
import clsx from "clsx";
import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { readState } from "@/features/forms/utils/responseState";
import { FormStatusBadge } from "@/features/forms-explorer/components/FormStatusBadge";
import { useMutationPublishForm, useMutationUpdateForm } from "../api/hooks";
import { Form } from "../api/types";
import { FormShareModal } from "@/features/share/components/FormShareModal";
import { NotificationsMenu } from "@/features/notifications/components/NotificationsMenu";
import { FormPublishedModal } from "./FormPublishedModal";
import { FormSendModal } from "@/features/send/components/FormSendModal";
import { flushPendingEdits } from "@/features/editor/hooks/flushRegistry";
import { useDraftConflictHandler } from "@/features/editor/hooks/useQuestionDrafts";

const TABS = [
  { key: "edit", label: "form.tabs.questions" },
  { key: "responses", label: "form.tabs.responses" },
  { key: "settings", label: "form.tabs.settings" },
] as const;

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

/** Editable title: saved on blur / Enter. */
const FormTitleInput = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const update = useMutationUpdateForm();
  const onConflict = useDraftConflictHandler(form.id);
  const [value, setValue] = useState(form.title);
  const canEdit = form.abilities.update;
  // Sized to the text (or the placeholder when empty) so the status sits right next to it;
  // proportional glyphs vary, hence the margin.
  const titleWidth = Math.min(
    Math.max(value.length, t("form.untitled").length) * 1.1 + 3,
    42,
  );

  useEffect(() => setValue(form.title), [form.title]);

  const save = () => {
    const title = value.trim();
    if (title === "") {
      setValue(form.title);
      return;
    }
    if (title === form.title) {
      return;
    }
    update.mutate(
      { id: form.id, title },
      {
        onError: (error) => {
          setValue(form.title);
          onConflict(error);
        },
      },
    );
  };

  return (
    <input
      className="forms__form-topbar__title"
      style={{ width: `${titleWidth}ch` }}
      value={value}
      readOnly={!canEdit}
      placeholder={t("form.untitled")}
      aria-label={t("form.title_label")}
      maxLength={255}
      onChange={(event) => setValue(event.target.value)}
      onBlur={save}
      onKeyDown={(event) => {
        if (event.key === "Enter") {
          event.currentTarget.blur();
        }
      }}
    />
  );
};

/** "Saving…" while a save is in flight, then "Saved" for two seconds before it fades away. */
const useSaveState = (saving: boolean) => {
  const [phase, setPhase] = useState<"idle" | "saving" | "saved">("idle");
  useEffect(() => {
    if (saving) {
      setPhase("saving");
      return;
    }
    setPhase((current) => (current === "saving" ? "saved" : current));
  }, [saving]);
  useEffect(() => {
    if (phase !== "saved") {
      return;
    }
    const timer = setTimeout(() => setPhase("idle"), 2000);
    return () => clearTimeout(timer);
  }, [phase]);
  return phase;
};

/** Back link, title, status, publish / copy link, and the Questions / Responses / Settings tabs. */
export const FormTopBar = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const { pathname } = useRouter();
  const publish = useMutationPublishForm();
  const savePhase = useSaveState(useIsMutating() > 0);
  const [shareOpen, setShareOpen] = useState(false);
  const [sendOpen, setSendOpen] = useState(false);
  const [publishedOpen, setPublishedOpen] = useState(false);

  const canPublish =
    form.abilities.publish &&
    (form.status === "draft" || form.has_unpublished_changes);
  const isPublished = form.status !== "draft" && form.current_version !== null;

  // Pending edits are queued first; the publish waits behind them in the draft mutation scope.
  const onPublish = () => {
    flushPendingEdits();
    publish.mutate(form.id, {
      onSuccess: () => setPublishedOpen(true),
    });
  };

  // The window is opened synchronously (popup blockers), then pointed at the preview once the
  // pending edits are saved, so the preview shows what was just typed.
  const openPreview = async (prefill = false) => {
    const preview = window.open("about:blank", "_blank");
    await flushPendingEdits();
    const url = `/forms/${form.id}/preview${prefill ? "?prefill=1" : ""}`;
    if (preview) {
      preview.location.href = url;
    } else {
      window.open(url, "_blank");
    }
  };

  return (
    <div className="forms__form-topbar">
      <div className="forms__form-topbar__row">
        <div className="forms__form-topbar__left">
          <Link
            href="/forms"
            className="forms__form-topbar__back"
            aria-label={t("form.back")}
          >
            <Icon name="arrow_back" />
            <span className="forms__form-topbar__back-label">
              {t("explorer.my_forms")}
            </span>
          </Link>
          <FormTitleInput form={form} />
          {/* "Accepting responses" is the normal state of a live form: only show exceptions. */}
          {readState(form) !== "open" && <FormStatusBadge form={form} />}
          <span
            className={clsx("forms__form-topbar__save", {
              "forms__form-topbar__save--hidden": savePhase === "idle",
            })}
            role="status"
          >
            {savePhase === "saving" ? t("editor.saving") : t("editor.saved")}
          </span>
          {form.status !== "draft" && form.has_unpublished_changes && (
            <Badge type="warning">{t("form.unpublished_changes")}</Badge>
          )}
        </div>
        <div className="forms__form-topbar__actions">
          <Button
            variant="tertiary"
            color="neutral"
            icon={<Icon name="visibility" />}
            title={t("form.preview.label")}
            onClick={() => openPreview()}
          >
            <span className="forms__form-topbar__label">
              {t("form.preview.label")}
            </span>
          </Button>
          <Button
            variant="tertiary"
            color="neutral"
            icon={<Icon name="send" />}
            title={isPublished ? t("send.button") : t("send.unpublished")}
            disabled={!isPublished}
            onClick={() => setSendOpen(true)}
          >
            <span className="forms__form-topbar__label">
              {t("send.button")}
            </span>
          </Button>
          {form.abilities.notifications_subscribe && (
            <NotificationsMenu formId={form.id} />
          )}
          {form.abilities.accesses_view && (
            <Button
              variant="tertiary"
              color="neutral"
              icon={<Icon name="group_add" />}
              title={t("share.button")}
              onClick={() => setShareOpen(true)}
            >
              <span className="forms__form-topbar__label">
                {t("share.button")}
              </span>
            </Button>
          )}
          {form.abilities.publish && (
            <Button
              color="brand"
              disabled={!canPublish || publish.isPending}
              onClick={onPublish}
            >
              {form.status === "draft"
                ? t("form.publish.label")
                : t("form.publish.changes")}
            </Button>
          )}
        </div>
      </div>
      {form.abilities.accesses_view && (
        <FormShareModal
          isOpen={shareOpen}
          onClose={() => setShareOpen(false)}
          form={form}
          onSend={isPublished ? () => setSendOpen(true) : undefined}
        />
      )}
      {isPublished && (
        <FormPublishedModal
          isOpen={publishedOpen}
          onClose={() => setPublishedOpen(false)}
          slug={form.slug}
          onMoreOptions={() => setSendOpen(true)}
        />
      )}
      {isPublished && (
        <FormSendModal
          isOpen={sendOpen}
          onClose={() => setSendOpen(false)}
          formId={form.id}
          onPrefill={() => openPreview(true)}
          onCollaborate={
            form.abilities.accesses_view ? () => setShareOpen(true) : undefined
          }
        />
      )}
      <div className="forms__form-topbar__tabs" role="tablist">
        {TABS.map((tab) => {
          const active = pathname === `/forms/[id]/${tab.key}`;
          return (
            <Link
              key={tab.key}
              role="tab"
              aria-selected={active}
              href={`/forms/${form.id}/${tab.key}`}
              className={clsx("forms__form-topbar__tab", {
                "forms__form-topbar__tab--active": active,
              })}
            >
              {t(tab.label)}
              {tab.key === "responses" && (
                <span className="forms__form-topbar__count">
                  {form.response_count}
                </span>
              )}
            </Link>
          );
        })}
      </div>
    </div>
  );
};
