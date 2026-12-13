import {
  Button,
  Input,
  Modal,
  ModalSize,
  Select,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useForm,
  useMutationRegenerateSlug,
  useMutationUpdateForm,
} from "@/features/forms/api/hooks";
import {
  formatDateTime,
  readState,
} from "@/features/forms/utils/responseState";
import { ResponseReach } from "@/features/forms/api/types";
import {
  buildEmbedSnippet,
  clampDimension,
  EMBED_DEFAULT_HEIGHT,
  EMBED_DEFAULT_WIDTH,
  QR_PNG_SIZE,
  qrFilename,
  respondUrl,
} from "../utils";

const QR_OPTIONS = { errorCorrectionLevel: "M", margin: 4 } as const;
const TABS = ["link", "embed", "qr", "prefill"] as const;
const REACHES: ResponseReach[] = ["public", "authenticated", "restricted"];
type Tab = (typeof TABS)[number];

const triggerDownload = (href: string, filename: string) => {
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
};

type FormSendModalProps = {
  isOpen: boolean;
  onClose: () => void;
  formId: string;
  /** Opens the pre-filled link builder (the preview page). */
  onPrefill: () => void;
  /** Opens the collaborators modal; omitted when the user cannot see accesses. */
  onCollaborate?: () => void;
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
  onPrefill,
  onCollaborate,
}: FormSendModalProps) => {
  const { t, i18n } = useTranslation();
  const { toast } = useToastProvider();
  const modals = useModals();
  const regenerate = useMutationRegenerateSlug();
  const updateForm = useMutationUpdateForm();
  const { data: form } = useForm(isOpen ? formId : undefined);
  const [width, setWidth] = useState(String(EMBED_DEFAULT_WIDTH));
  const [height, setHeight] = useState(String(EMBED_DEFAULT_HEIGHT));

  const [tab, setTab] = useState<Tab>("link");
  const [qrSvg, setQrSvg] = useState("");

  const state = form ? readState(form) : "open";
  const sendStatus =
    state === "open" || state === "draft"
      ? t("send.status.accepting")
      : state === "not_yet_open" && form?.opens_at
        ? t("send.status.not_yet_open", {
            date: formatDateTime(form.opens_at, i18n.language),
          })
        : t("send.status.closed");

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

  useEffect(() => {
    if (!url || tab !== "qr") {
      return;
    }
    let cancelled = false;
    import("qrcode").then(async (QRCode) => {
      const svg = await QRCode.toString(url, { ...QR_OPTIONS, type: "svg" });
      if (!cancelled) {
        setQrSvg(svg);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [url, tab]);

  const downloadSvg = () => {
    const blob = new Blob([qrSvg], { type: "image/svg+xml" });
    const href = URL.createObjectURL(blob);
    triggerDownload(href, qrFilename(form?.title ?? "", "svg"));
    URL.revokeObjectURL(href);
  };

  const downloadPng = async () => {
    const QRCode = await import("qrcode");
    const href = await QRCode.toDataURL(url, {
      ...QR_OPTIONS,
      width: QR_PNG_SIZE,
    });
    triggerDownload(href, qrFilename(form?.title ?? "", "png"));
  };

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
          <div
            className="forms__send__tabs"
            role="tablist"
            aria-label={t("send.tabs.label")}
          >
            {TABS.map((key) => (
              <button
                key={key}
                type="button"
                role="tab"
                id={`forms-send-tab-${key}`}
                aria-selected={tab === key}
                aria-controls={`forms-send-panel-${key}`}
                tabIndex={tab === key ? 0 : -1}
                className={clsx("forms__send__tab", {
                  "forms__send__tab--active": tab === key,
                })}
                onClick={() => setTab(key)}
                onKeyDown={(event) => {
                  const step =
                    event.key === "ArrowRight"
                      ? 1
                      : event.key === "ArrowLeft"
                        ? -1
                        : 0;
                  if (!step) {
                    return;
                  }
                  event.preventDefault();
                  const next =
                    TABS[
                      (TABS.indexOf(key) + step + TABS.length) % TABS.length
                    ];
                  setTab(next);
                  document.getElementById(`forms-send-tab-${next}`)?.focus();
                }}
              >
                {t(`send.tabs.${key}`)}
              </button>
            ))}
          </div>
          {tab === "link" && (
            <div
              className="forms__send__section"
              role="tabpanel"
              id="forms-send-panel-link"
              aria-labelledby="forms-send-tab-link"
            >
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
              <Select
                clearable={false}
                label={t("send.reach.label")}
                disabled={!form.abilities.update}
                value={form.response_reach}
                options={REACHES.map((reach) => ({
                  value: reach,
                  label: t(`settings.responses.reaches.${reach}`),
                }))}
                onChange={(event) =>
                  updateForm.mutate({
                    id: form.id,
                    response_reach: String(event.target.value) as ResponseReach,
                  })
                }
                fullWidth
              />
              <p className="forms__send__hint">{sendStatus}</p>
              <p className="forms__send__hint">
                {t("send.share_hint")}{" "}
                {onCollaborate && (
                  <button
                    type="button"
                    className="forms__send__linkbtn"
                    onClick={() => {
                      onClose();
                      onCollaborate();
                    }}
                  >
                    {t("send.collaborate")}
                  </button>
                )}
              </p>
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
          )}
          {tab === "prefill" && (
            <div
              className="forms__send__section"
              role="tabpanel"
              id="forms-send-panel-prefill"
              aria-labelledby="forms-send-tab-prefill"
            >
              <h3 className="forms__send__title">{t("send.prefill.title")}</h3>
              <p className="forms__send__hint">
                {t("send.prefill.description")}
              </p>
              <div>
                <Button
                  variant="secondary"
                  icon={<Icon name="edit_note" />}
                  onClick={() => {
                    onClose();
                    onPrefill();
                  }}
                >
                  {t("send.prefill.button")}
                </Button>
              </div>
            </div>
          )}
          {tab === "embed" && (
            <div
              className="forms__send__section"
              role="tabpanel"
              id="forms-send-panel-embed"
              aria-labelledby="forms-send-tab-embed"
            >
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
          )}
          {tab === "qr" && (
            <div
              className="forms__send__section forms__send__section--qr"
              role="tabpanel"
              id="forms-send-panel-qr"
              aria-labelledby="forms-send-tab-qr"
            >
              <div
                className="forms__send__qr"
                role="img"
                aria-label={t("send.qr.alt")}
                dangerouslySetInnerHTML={{ __html: qrSvg }}
              />
              <div className="forms__send__qr-actions">
                <Button
                  variant="secondary"
                  icon={<Icon name="download" />}
                  disabled={!qrSvg}
                  onClick={downloadPng}
                >
                  {t("send.qr.png")}
                </Button>
                <Button
                  variant="secondary"
                  icon={<Icon name="download" />}
                  disabled={!qrSvg}
                  onClick={downloadSvg}
                >
                  {t("send.qr.svg")}
                </Button>
              </div>
              <p className="forms__send__hint">{t("send.qr.hint")}</p>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
};
