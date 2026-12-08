import {
  Button,
  Input,
  Modal,
  ModalSize,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useTranslation } from "react-i18next";

type Props = {
  url: string;
  /** No answered question has a key: the link is the plain respond link. */
  empty: boolean;
  /** The draft differs from the published version the link points to. */
  unpublishedChanges: boolean;
  onClose: () => void;
};

/** Shows the generated pre-filled respond link, with a copy button. */
export const PrefillLinkModal = ({
  url,
  empty,
  unpublishedChanges,
  onClose,
}: Props) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const copy = async () => {
    await navigator.clipboard.writeText(url);
    toast(t("form.copy_link.success"), VariantType.SUCCESS);
  };
  return (
    <Modal
      isOpen
      onClose={onClose}
      size={ModalSize.MEDIUM}
      aria-label={t("prefill.title")}
      title={t("prefill.title")}
      rightActions={<Button onClick={onClose}>{t("send.done")}</Button>}
    >
      <div className="forms__prefill">
        <div className="forms__prefill__row">
          <Input
            label={t("prefill.label")}
            hideLabel
            value={url}
            readOnly
            fullWidth
            onFocus={(event) => event.currentTarget.select()}
          />
          <Button
            icon={
              <span className="material-icons" aria-hidden="true">
                content_copy
              </span>
            }
            onClick={copy}
          >
            {t("send.copy")}
          </Button>
        </div>
        {empty && <p className="forms__prefill__hint">{t("prefill.empty")}</p>}
        {unpublishedChanges && (
          <p className="forms__prefill__hint" role="status">
            {t("prefill.unpublished")}
          </p>
        )}
        <p className="forms__prefill__hint">{t("prefill.hint")}</p>
      </div>
    </Modal>
  );
};
