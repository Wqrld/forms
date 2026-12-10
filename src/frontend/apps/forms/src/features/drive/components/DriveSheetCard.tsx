import {
  Button,
  DropdownMenu,
  Spinner,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Form } from "@/features/forms/api/types";
import { formatRelativeDate } from "@/features/forms/utils/date";
import { getDriveConnectUrl } from "../api/driveApi";
import {
  useDriveConnection,
  useDriveSpreadsheet,
  useMutationCreateDriveSpreadsheet,
  useMutationSyncDriveSpreadsheet,
  useMutationUnlinkDriveSpreadsheet,
} from "../api/hooks";
import { DriveSpreadsheet } from "../api/types";
import { useDriveErrorToast } from "../hooks/useDriveErrorToast";
import { getSheetState, SHEET_STATE_TONE } from "../utils";
import { CreateSheetModal } from "./CreateSheetModal";

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

const connectDrive = () => {
  window.location.assign(getDriveConnectUrl(window.location.href));
};

const StatusLine = ({ sheet }: { sheet: DriveSpreadsheet }) => {
  const { t, i18n } = useTranslation();
  const state = getSheetState(sheet);
  return (
    <span
      className={clsx(
        "forms__drive__status",
        `forms__drive__status--${SHEET_STATE_TONE[state]}`,
      )}
      role="status"
    >
      {state === "syncing" ? (
        <Spinner size="sm" />
      ) : (
        <span className="forms__drive__dot" aria-hidden="true" />
      )}
      {t(`drive.state.${state}`, {
        ago: sheet.last_synced_at
          ? formatRelativeDate(sheet.last_synced_at, i18n.language)
          : "",
        name: sheet.owner.full_name || sheet.owner.short_name,
      })}
    </span>
  );
};

/**
 * The "Spreadsheet in Drive" card of the Responses tab: connect Drive, create the spreadsheet,
 * then its sync status with Open in Drive, Sync now and Unlink.
 */
export const DriveSheetCard = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const modals = useModals();
  const { toast } = useToastProvider();
  useDriveErrorToast();
  const [creating, setCreating] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const canManage = form.abilities.drive_link_manage;
  const spreadsheet = useDriveSpreadsheet(form.id);
  const connection = useDriveConnection(canManage);
  const create = useMutationCreateDriveSpreadsheet(form.id);
  const sync = useMutationSyncDriveSpreadsheet(form.id);
  const unlink = useMutationUnlinkDriveSpreadsheet(form.id);

  if (spreadsheet.isPending || spreadsheet.isError) {
    return null;
  }
  const sheet = spreadsheet.data;
  if (!sheet && (!canManage || connection.isPending)) {
    return null;
  }

  const onCreate = (fileFormat: "xlsx" | "ods") =>
    create.mutate(fileFormat, {
      onSuccess: () => {
        setCreating(false);
        toast(t("drive.create.success"), VariantType.SUCCESS);
      },
    });

  const onUnlink = async () => {
    const decision = await modals.confirmationModal({
      title: t("drive.unlink.title"),
      children: t("drive.unlink.description"),
    });
    if (decision === "yes") {
      unlink.mutate(undefined, {
        onSuccess: () => toast(t("drive.unlink.success"), VariantType.SUCCESS),
      });
    }
  };

  let text;
  let actions;
  if (!sheet) {
    const connected = !!connection.data?.connected;
    text = (
      <>
        <b>{t("drive.card.title")}</b>
        <span>
          {connected ? t("drive.card.connected") : t("drive.card.description")}
        </span>
      </>
    );
    actions = connected ? (
      <Button icon={<Icon name="add" />} onClick={() => setCreating(true)}>
        {t("drive.create.submit")}
      </Button>
    ) : (
      <Button
        variant="secondary"
        color="neutral"
        icon={<Icon name="add_to_drive" />}
        onClick={connectDrive}
      >
        {t("drive.connect")}
      </Button>
    );
  } else {
    const state = getSheetState(sheet);
    text = (
      <>
        <b>
          {t("drive.file_name", {
            title: form.title,
            format: sheet.file_format,
          })}
        </b>
        <span className="forms__drive__meta">
          {t("drive.default_folder")}
          <span aria-hidden="true">·</span>
          <StatusLine sheet={sheet} />
        </span>
      </>
    );
    const options = [
      ...(state !== "broken"
        ? [
            {
              label: t("drive.sync_now"),
              icon: <Icon name="sync" />,
              callback: () => sync.mutate(),
            },
          ]
        : []),
      {
        label: t("drive.unlink.label"),
        icon: <Icon name="link_off" />,
        variant: "danger" as const,
        callback: onUnlink,
      },
    ];
    actions = (
      <>
        {state === "revoked" && sheet.is_owner && (
          <Button variant="secondary" color="neutral" onClick={connectDrive}>
            {t("drive.reconnect")}
          </Button>
        )}
        {state === "broken" && canManage && (
          <Button
            variant="secondary"
            color="neutral"
            onClick={() => setCreating(true)}
          >
            {t("drive.recreate")}
          </Button>
        )}
        {sheet.open_url && state !== "broken" && (
          <Button
            variant="tertiary"
            color="neutral"
            icon={<Icon name="open_in_new" />}
            href={sheet.open_url}
            target="_blank"
            rel="noopener noreferrer"
          >
            {t("drive.open")}
          </Button>
        )}
        {canManage && (
          <DropdownMenu
            isOpen={menuOpen}
            onOpenChange={setMenuOpen}
            options={options}
          >
            <Button
              variant="tertiary"
              color="neutral"
              aria-label={t("drive.options")}
              icon={<Icon name="more_vert" />}
              disabled={sync.isPending || unlink.isPending}
              onClick={() => setMenuOpen((open) => !open)}
            />
          </DropdownMenu>
        )}
      </>
    );
  }

  return (
    <div className="forms__drive">
      <div className="forms__drive__icon">
        <Icon name="table_chart" />
      </div>
      <div className="forms__drive__text">{text}</div>
      <div className="forms__drive__actions">{actions}</div>
      {creating && (
        <CreateSheetModal
          formTitle={form.title}
          isPending={create.isPending}
          onCreate={onCreate}
          onClose={() => setCreating(false)}
        />
      )}
    </div>
  );
};
