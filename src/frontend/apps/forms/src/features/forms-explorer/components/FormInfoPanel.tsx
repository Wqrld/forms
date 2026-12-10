import {
  Button,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import Link from "next/link";
import { useTranslation } from "react-i18next";
import { useConfig } from "@/features/config/ConfigProvider";
import { useDriveSpreadsheet } from "@/features/drive/api/hooks";
import { useForm } from "@/features/forms/api/hooks";
import { FormListItem, ResponseReach } from "@/features/forms/api/types";
import { formatRelativeDate } from "@/features/forms/utils/date";
import { useFormAccesses } from "@/features/share/api/hooks";
import { respondUrl } from "@/features/send/utils";
import { TRASHBIN_CUTOFF_DAYS, trashDaysLeft } from "../utils/trash";
import { countCollaborators } from "../utils/view";
import { FormStatusBadge } from "./FormStatusBadge";

const Row = ({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) => (
  <div className="forms__info-row">
    <span className="forms__info-row__label">{label}</span>
    <div className="forms__info-row__value">{children}</div>
  </div>
);

const useFormatDate = () => {
  const { i18n } = useTranslation();
  return (iso: string) =>
    new Intl.DateTimeFormat(i18n.language, { dateStyle: "medium" }).format(
      new Date(iso),
    );
};

/** Details of a live form: needs its detail (slug, reach), accesses and Drive file. */
const LiveDetails = ({ form }: { form: FormListItem }) => {
  const { t, i18n } = useTranslation();
  const { toast } = useToastProvider();
  const { config } = useConfig();
  const formatDate = useFormatDate();
  const detail = useForm(form.id);
  const accesses = useFormAccesses(form.id, !!form.abilities.accesses_view);
  const canSeeResponses = !!form.abilities.responses_list;
  const sheet = useDriveSpreadsheet(
    form.id,
    !!config?.DRIVE_INTEGRATION_ENABLED && canSeeResponses,
  );

  const owner = accesses.data?.find((access) => access.role === "owner")?.user;
  const collaborators = countCollaborators(accesses.data);
  const reach: ResponseReach | undefined = detail.data?.response_reach;
  const url = detail.data
    ? respondUrl(window.location.origin, detail.data.slug)
    : "";

  const copy = async () => {
    await navigator.clipboard.writeText(url);
    toast(t("explorer.info.link_copied"), VariantType.SUCCESS);
  };

  return (
    <>
      {owner && <Row label={t("explorer.info.owner")}>{owner.full_name}</Row>}
      <Row label={t("explorer.info.created")}>
        {formatDate(form.created_at)}
      </Row>
      <Row label={t("explorer.info.modified")}>
        {formatRelativeDate(form.updated_at, i18n.language)}
      </Row>
      <Row label={t("explorer.info.responses")}>
        <b className="forms__info-row__num">{form.response_count}</b>
        {form.last_response_at && (
          <small className="forms__info-row__hint">
            {t("explorer.info.last_response", {
              when: formatRelativeDate(form.last_response_at, i18n.language),
            })}
          </small>
        )}
      </Row>
      {reach && (
        <Row label={t("explorer.info.reach")}>
          {t(`settings.responses.reaches.${reach}`)}
        </Row>
      )}
      {form.abilities.accesses_view && accesses.data && (
        <Row label={t("explorer.info.sharing")}>
          {collaborators === 0
            ? t("explorer.info.sharing_none")
            : t("explorer.info.sharing_people", { count: collaborators })}
        </Row>
      )}
      {config?.DRIVE_INTEGRATION_ENABLED &&
        canSeeResponses &&
        !sheet.isLoading && (
          <Row label={t("explorer.info.drive")}>
            {sheet.data?.open_url ? (
              <a href={sheet.data.open_url} target="_blank" rel="noreferrer">
                {t("drive.open")}
              </a>
            ) : sheet.data ? (
              t("explorer.info.drive_linked")
            ) : (
              <span className="forms__info-row__hint">
                {t("explorer.info.drive_none")}
              </span>
            )}
          </Row>
        )}
      {form.status !== "draft" && url && (
        <Row label={t("explorer.info.link")}>
          <div className="forms__info-row__link">
            <code>{url}</code>
            <Button
              variant="tertiary"
              color="neutral"
              size="small"
              aria-label={t("explorer.info.copy_link")}
              title={t("explorer.info.copy_link")}
              icon={
                <span className="material-icons" aria-hidden="true">
                  content_copy
                </span>
              }
              onClick={copy}
            />
          </div>
        </Row>
      )}
    </>
  );
};

const TrashDetails = ({ form }: { form: FormListItem }) => {
  const { t, i18n } = useTranslation();
  const formatDate = useFormatDate();
  return (
    <>
      <Row label={t("explorer.info.created")}>
        {formatDate(form.created_at)}
      </Row>
      <Row label={t("explorer.info.responses")}>
        <b className="forms__info-row__num">{form.response_count}</b>
      </Row>
      {form.deleted_at && (
        <>
          <Row label={t("explorer.trash.deleted_column")}>
            {formatRelativeDate(form.deleted_at, i18n.language)}
          </Row>
          <Row label={t("explorer.trash.time_left")}>
            {t("explorer.trash.days_left", {
              count: trashDaysLeft(form.deleted_at, TRASHBIN_CUTOFF_DAYS),
            })}
          </Row>
        </>
      )}
    </>
  );
};

type Props = {
  form: FormListItem | null;
  inTrash?: boolean;
  onClose: () => void;
};

/** Right-hand panel with the details of the selected form. */
export const FormInfoPanel = ({ form, inTrash = false, onClose }: Props) => {
  const { t } = useTranslation();
  return (
    <aside className="forms__info" aria-label={t("explorer.info.aria")}>
      <div className="forms__info__head">
        <h2 className="forms__info__title">
          {form ? form.title || t("form.untitled") : t("explorer.info.title")}
        </h2>
        <Button
          variant="tertiary"
          color="neutral"
          size="small"
          aria-label={t("explorer.info.close")}
          icon={
            <span className="material-icons" aria-hidden="true">
              close
            </span>
          }
          onClick={onClose}
        />
      </div>
      {!form ? (
        <div className="forms__info__empty">
          <span className="material-icons" aria-hidden="true">
            info
          </span>
          <span>{t("explorer.info.empty")}</span>
        </div>
      ) : (
        <>
          {!inTrash && (
            <div className="forms__info__actions">
              <Link
                href={`/forms/${form.id}/edit`}
                className="forms__info__open"
              >
                <span className="material-icons" aria-hidden="true">
                  edit
                </span>
                {t("explorer.actions.open")}
              </Link>
            </div>
          )}
          {!inTrash && (
            <Row label={t("explorer.columns.status")}>
              <FormStatusBadge form={form} />
            </Row>
          )}
          {inTrash ? (
            <TrashDetails form={form} />
          ) : (
            <LiveDetails key={form.id} form={form} />
          )}
        </>
      )}
    </aside>
  );
};
