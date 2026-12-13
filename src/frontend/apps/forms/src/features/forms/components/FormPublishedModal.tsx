import {
  Button,
  Input,
  Modal,
  ModalSize,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";
import { respondUrl } from "@/features/send/utils";

type FormPublishedModalProps = {
  isOpen: boolean;
  onClose: () => void;
  slug: string;
  /** Opens the full send modal (embed, QR code…). */
  onMoreOptions: () => void;
};

/** Shown after a publish: the public link people can use to fill in the form. */
export const FormPublishedModal = ({
  isOpen,
  onClose,
  slug,
  onMoreOptions,
}: FormPublishedModalProps) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const url = respondUrl(window.location.origin, slug);

  const copy = async () => {
    await navigator.clipboard.writeText(url);
    toast(t("form.copy_link.success"), VariantType.SUCCESS);
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      size={ModalSize.MEDIUM}
      aria-label={t("form.published_modal.aria_label")}
      title={t("form.published_modal.title")}
      leftActions={
        <Button
          variant="tertiary"
          onClick={() => {
            onClose();
            onMoreOptions();
          }}
        >
          {t("form.published_modal.more")}
        </Button>
      }
      rightActions={
        <>
          <Button
            variant="secondary"
            onClick={() => window.open(url, "_blank", "noopener")}
          >
            {t("form.published_modal.open")}
          </Button>
          <Button onClick={onClose}>{t("send.done")}</Button>
        </>
      }
    >
      <p>{t("form.published_modal.description")}</p>
      <div style={{ display: "flex", gap: 8, alignItems: "flex-end" }}>
        <div style={{ flex: 1 }}>
          <Input
            label={t("form.published_modal.link_label")}
            value={url}
            fullWidth
            readOnly
            onFocus={(event) => event.currentTarget.select()}
          />
        </div>
        <Button variant="secondary" onClick={copy}>
          {t("send.copy")}
        </Button>
      </div>
    </Modal>
  );
};
