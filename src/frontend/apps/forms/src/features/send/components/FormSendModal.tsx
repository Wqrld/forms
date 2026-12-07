import {
  Button,
  Input,
  Modal,
  ModalSize,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useForm, useMutationRegenerateSlug } from "@/features/forms/api/hooks";
import {
  buildEmbedSnippet,
  clampDimension,
  EMBED_DEFAULT_HEIGHT,
  EMBED_DEFAULT_WIDTH,
  respondUrl,
} from "../utils";

type FormSendModalProps = {
  isOpen: boolean;
  onClose: () => void;
  formId: string;
};

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

/**
 * Send modal of a published form: the respond link and an `<iframe>` embed snippet.
 * The form is read from the query cache (or fetched), as list items carry no slug.
 */
export const FormSendModal = ({
  isOpen,
  onClose,
  formId,
}: FormSendModalProps) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const modals = useModals();
  const regenerate = useMutationRegenerateSlug();
  const { data: form } = useForm(isOpen ? formId : undefined);
  const [width, setWidth] = useState(String(EMBED_DEFAULT_WIDTH));
  const [height, setHeight] = useState(String(EMBED_DEFAULT_HEIGHT));

  const url = form ? respondUrl(window.location.origin, form.slug) : "";
  const snippet = useMemo(
    () =>
      form
        ? buildEmbedSnippet({
            url,
            title: form.title || t("form.untitled"),
            width: clampDimension(width, EMBED_DEFAULT_WIDTH),
            height: clampDimension(height, EMBED_DEFAULT_HEIGHT),
          })
        : "",
    [form, url, width, height, t],
  );

  const copy = async (value: string, message: string) => {
    await navigator.clipboard.writeText(value);
    toast(message, VariantType.SUCCESS);
  };

  const resetLink = async () => {
    const decision = await modals.confirmationModal({
      title: t("send.reset.title"),
      children: t("send.reset.description"),
    });
    if (decision !== "yes") {
      return;
    }
    regenerate.mutate(formId, {
      onSuccess: () => toast(t("send.reset.success"), VariantType.SUCCESS),
    });
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      size={ModalSize.MEDIUM}
      aria-label={t("send.aria_label")}
      title={t("send.title", { title: form?.title || t("form.untitled") })}
      rightActions={<Button onClick={onClose}>{t("send.done")}</Button>}
    >
      {form && (
        <div className="forms__send">
          <div className="forms__send__section">
            <h3 className="forms__send__title">{t("send.link.title")}</h3>
            <div className="forms__send__row">
              <Input
                label={t("send.link.label")}
                hideLabel
                value={url}
                readOnly
                fullWidth
                onFocus={(event) => event.currentTarget.select()}
              />
              <Button
                icon={<Icon name="content_copy" />}
                onClick={() => copy(url, t("form.copy_link.success"))}
              >
                {t("send.copy")}
              </Button>
            </div>
            <p className="forms__send__hint">
              {form.accepting_responses
                ? t("send.status.accepting")
                : t("send.status.closed")}{" "}
              {t(`send.reach.${form.response_reach}`)}{" "}
              {form.abilities.update && (
                <Link href={`/forms/${form.id}/settings`} onClick={onClose}>
                  {t("send.change")}
                </Link>
              )}
            </p>
            <p className="forms__send__hint">{t("send.share_hint")}</p>
            {form.abilities.accesses_manage && (
              <div>
                <Button
                  variant="secondary"
                  color="neutral"
                  size="small"
                  icon={<Icon name="refresh" />}
                  disabled={regenerate.isPending}
                  onClick={resetLink}
                >
                  {t("send.reset.button")}
                </Button>
              </div>
            )}
          </div>
          <div className="forms__send__section">
            <h3 className="forms__send__title">{t("send.embed.title")}</h3>
            <div className="forms__send__sizes">
              <Input
                label={t("send.embed.width")}
                type="number"
                min={100}
                value={width}
                onChange={(event) => setWidth(event.target.value)}
              />
              <Input
                label={t("send.embed.height")}
                type="number"
                min={100}
                value={height}
                onChange={(event) => setHeight(event.target.value)}
              />
            </div>
            <pre
              className="forms__send__code"
              aria-label={t("send.embed.code")}
            >
              {snippet}
            </pre>
            <div>
              <Button
                variant="secondary"
                icon={<Icon name="content_copy" />}
                onClick={() => copy(snippet, t("send.embed.copied"))}
              >
                {t("send.embed.copy")}
              </Button>
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
};
