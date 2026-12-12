import {
  Button,
  DropdownMenu,
  Switch,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import clsx from "clsx";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  useMutationDeleteAllResponses,
  useMutationExportResponses,
  useMutationToggleAccepting,
} from "@/features/forms/api/hooks";
import { ExportFormat, Form } from "@/features/forms/api/types";
import { isLimitedByRules } from "@/features/forms/utils/responseState";
import { FormStatusBadge } from "@/features/forms-explorer/components/FormStatusBadge";
import { useConfig } from "@/features/config/ConfigProvider";
import { DriveSheetCard } from "@/features/drive/components/DriveSheetCard";
import { ResponsesSummaryView } from "./ResponsesSummaryView";
import { ResponsesIndividualView } from "./ResponsesIndividualView";
import { ResponsesTableView } from "./ResponsesTableView";

type View = "summary" | "table" | "individual";
const VIEWS: View[] = ["summary", "table", "individual"];

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

const EXPORT_FORMATS: { format: ExportFormat; label: string }[] = [
  { format: "csv", label: "responses.export.csv" },
  { format: "xlsx", label: "responses.export.xlsx" },
  { format: "ods", label: "responses.export.ods" },
];

const Toolbar = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const modals = useModals();
  const { toast } = useToastProvider();
  const [menuOpen, setMenuOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const deleteAll = useMutationDeleteAllResponses();
  const exportResponses = useMutationExportResponses();
  const toggle = useMutationToggleAccepting();
  const isPublished = form.status !== "draft" && form.current_version !== null;

  const onExport = (format: ExportFormat) =>
    exportResponses.mutate(
      { formId: form.id, format },
      {
        onSuccess: ({ queued }) => {
          if (queued) {
            toast(t("responses.export.queued"), VariantType.INFO);
          }
        },
      },
    );

  const onDeleteAll = async () => {
    const decision = await modals.deleteConfirmationModal({
      title: t("responses.delete_all.title"),
      children: t("responses.delete_all.description", {
        count: form.response_count,
      }),
    });
    if (decision === "delete") {
      deleteAll.mutate(form.id, {
        onSuccess: () =>
          toast(t("responses.delete_all.success"), VariantType.SUCCESS),
      });
    }
  };

  return (
    <div className="forms__responses__toolbar-actions">
      {isPublished && isLimitedByRules(form) && (
        // Why the form is closed (or not open yet) although the switch may be on.
        <FormStatusBadge form={form} />
      )}
      {isPublished && (
        <Switch
          label={t("responses.accepting")}
          labelSide="left"
          checked={form.accepting_responses}
          disabled={!form.abilities.toggle_accepting || toggle.isPending}
          onChange={(event) =>
            toggle.mutate({ id: form.id, accepting: event.target.checked })
          }
        />
      )}
      {form.abilities.responses_export && (
        <DropdownMenu
          isOpen={menuOpen}
          onOpenChange={setMenuOpen}
          options={EXPORT_FORMATS.map(({ format, label }) => ({
            label: t(label),
            callback: () => onExport(format),
          }))}
        >
          <Button
            variant="secondary"
            color="neutral"
            icon={<Icon name="download" />}
            disabled={exportResponses.isPending}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {t("responses.export.label")}
          </Button>
        </DropdownMenu>
      )}
      {form.abilities.responses_delete && form.response_count > 0 && (
        <DropdownMenu
          isOpen={moreOpen}
          onOpenChange={setMoreOpen}
          options={[
            {
              label: t("responses.delete_all.label"),
              icon: <Icon name="delete_sweep" />,
              variant: "danger",
              callback: onDeleteAll,
            },
          ]}
        >
          <Button
            variant="tertiary"
            color="neutral"
            aria-label={t("responses.more")}
            icon={<Icon name="more_vert" />}
            disabled={deleteAll.isPending}
            onClick={() => setMoreOpen((open) => !open)}
          />
        </DropdownMenu>
      )}
    </div>
  );
};

/** The Responses tab: toolbar, Summary / Table switch and the selected view. */
export const ResponsesPage = ({ form }: { form: Form }) => {
  const { t } = useTranslation();
  const { config } = useConfig();
  const [view, setView] = useState<View>("summary");
  // Response the Individual view opens on (set by a click in the table).
  const [focusId, setFocusId] = useState<string | null>(null);

  if (!form.abilities.responses_list) {
    return (
      <div className="forms__responses">
        <div className="forms__responses__empty" role="status">
          <Icon name="lock" />
          <p className="forms__responses__empty-title">
            {t("responses.no_access.title")}
          </p>
          <p className="forms__responses__empty-text">
            {t("responses.no_access.description")}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div
      className={clsx("forms__responses", {
        "forms__responses--table": view === "table",
      })}
    >
      <div className="forms__responses__toolbar">
        <div className="forms__responses__heading">
          <h2 className="forms__responses__count">
            {t("responses.count", { count: form.response_count })}
          </h2>
          <div
            className="forms__responses__switch"
            role="tablist"
            aria-label={t("responses.view")}
          >
            {VIEWS.map((key) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={view === key}
                className={clsx("forms__responses__switch-item", {
                  "forms__responses__switch-item--active": view === key,
                })}
                onClick={() => {
                  setFocusId(null);
                  setView(key);
                }}
              >
                {t(`responses.views.${key}`)}
              </button>
            ))}
          </div>
        </div>
        <Toolbar form={form} />
      </div>
      {config?.DRIVE_INTEGRATION_ENABLED && <DriveSheetCard form={form} />}
      {view === "summary" && <ResponsesSummaryView form={form} />}
      {view === "table" && (
        <ResponsesTableView
          form={form}
          onOpen={(id) => {
            setFocusId(id);
            setView("individual");
          }}
        />
      )}
      {view === "individual" && (
        <ResponsesIndividualView form={form} initialId={focusId} />
      )}
    </div>
  );
};
