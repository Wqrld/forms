import {
  Button,
  DropdownMenu,
  Spinner,
  useModals,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  flattenForms,
  useMutationHardDeleteForm,
  useMutationRestoreForm,
  useTrashbin,
} from "@/features/forms/api/hooks";
import { FormListItem } from "@/features/forms/api/types";
import { formatRelativeDate } from "@/features/forms/utils/date";
import { useExplorerState } from "../hooks/useExplorerState";
import { TRASHBIN_CUTOFF_DAYS, trashDaysLeft } from "../utils/trash";
import { findSelected } from "../utils/view";
import { ExplorerShell } from "./ExplorerShell";
import { ExplorerToolbar } from "./ExplorerToolbar";
import { FormCard } from "./FormCard";
import { FormInfoPanel } from "./FormInfoPanel";

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

const TrashRowMenu = ({ form }: { form: FormListItem }) => {
  const { t } = useTranslation();
  const modals = useModals();
  const { toast } = useToastProvider();
  const [isOpen, setIsOpen] = useState(false);
  const restore = useMutationRestoreForm();
  const hardDelete = useMutationHardDeleteForm();
  const title = form.title || t("form.untitled");

  const onRestore = () =>
    restore.mutate(form.id, {
      onSuccess: () =>
        toast(t("explorer.trash.restored", { title }), VariantType.SUCCESS),
    });

  const onHardDelete = async () => {
    const decision = await modals.deleteConfirmationModal({
      title: t("explorer.trash.delete_forever.title"),
      children: t("explorer.trash.delete_forever.description", { title }),
    });
    if (decision === "delete") {
      hardDelete.mutate(form.id, {
        onSuccess: () =>
          toast(t("explorer.trash.deleted", { title }), VariantType.SUCCESS),
      });
    }
  };

  return (
    <DropdownMenu
      isOpen={isOpen}
      onOpenChange={setIsOpen}
      options={[
        {
          label: t("explorer.trash.restore"),
          icon: <Icon name="restore_from_trash" />,
          isHidden: !form.abilities.restore,
          callback: onRestore,
        },
        {
          label: t("explorer.trash.delete_forever.action"),
          icon: <Icon name="delete_forever" />,
          variant: "danger",
          isHidden: !form.abilities.hard_delete,
          callback: onHardDelete,
        },
      ]}
    >
      <Button
        variant="tertiary"
        color="neutral"
        size="small"
        aria-label={t("explorer.actions.label", { title })}
        icon={<Icon name="more_horiz" />}
        onClick={() => setIsOpen((open) => !open)}
      />
    </DropdownMenu>
  );
};

/** Forms the user deleted, restorable until the trashbin cutoff. */
export const TrashList = () => {
  const { t, i18n } = useTranslation();
  const query = useTrashbin();
  const forms = flattenForms(query.data);
  const count = query.data?.pages[0]?.count ?? 0;
  const ui = useExplorerState();
  const selected = findSelected(forms, ui.selectedId);

  return (
    <ExplorerShell
      panel={
        ui.infoOpen && (
          <FormInfoPanel
            inTrash
            form={selected}
            onClose={() => ui.setInfoOpen(false)}
          />
        )
      }
    >
      <div className="forms__explorer">
        <div className="forms__explorer__head">
          <h1 className="forms__explorer__title">
            {t("explorer.scope.trash")}
          </h1>
          {query.data && (
            <span className="forms__explorer__count">
              {t("explorer.count", { count })}
            </span>
          )}
          <ExplorerToolbar
            viewMode={ui.viewMode}
            onViewModeChange={ui.setViewMode}
            infoOpen={ui.infoOpen}
            onInfoToggle={() => ui.setInfoOpen(!ui.infoOpen)}
          />
        </div>
        <p className="forms__explorer__notice">
          {t("explorer.trash.notice", { count: TRASHBIN_CUTOFF_DAYS })}
        </p>
        <div className="forms__explorer__card">
          {query.isLoading ? (
            <div className="forms__explorer__loading">
              <Spinner />
            </div>
          ) : forms.length === 0 ? (
            <div className="forms__explorer-empty">
              <span className="material-icons" aria-hidden="true">
                delete_outline
              </span>
              <strong>{t("explorer.trash.empty.title")}</strong>
              <span>{t("explorer.trash.empty.description")}</span>
            </div>
          ) : ui.viewMode === "grid" ? (
            <ul className="forms__cards">
              {forms.map((form) => (
                <FormCard
                  key={form.id}
                  form={form}
                  selected={selected?.id === form.id}
                  onSelect={() => ui.setSelectedId(form.id)}
                  href={null}
                  openOnClick={false}
                  badge={null}
                  meta={
                    form.deleted_at
                      ? t("explorer.trash.days_left", {
                          count: trashDaysLeft(form.deleted_at),
                        })
                      : ""
                  }
                  menu={<TrashRowMenu form={form} />}
                />
              ))}
            </ul>
          ) : (
            <div className="forms__explorer-grid__wrap">
              <table className="forms__explorer-grid">
                <thead>
                  <tr>
                    <th>{t("explorer.columns.name")}</th>
                    <th>{t("explorer.trash.deleted_column")}</th>
                    <th>{t("explorer.trash.time_left")}</th>
                    <th>
                      <span className="forms__visually-hidden">
                        {t("explorer.columns.actions")}
                      </span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {forms.map((form) => (
                    <tr
                      key={form.id}
                      className="forms__explorer-grid__row"
                      aria-selected={selected?.id === form.id}
                      tabIndex={0}
                      onClick={() => ui.setSelectedId(form.id)}
                      onKeyDown={(event) => {
                        if (
                          event.key === " " &&
                          event.target === event.currentTarget
                        ) {
                          event.preventDefault();
                          ui.setSelectedId(form.id);
                        }
                      }}
                    >
                      <td>
                        <div className="forms__explorer-grid__name">
                          <span className="forms__explorer-grid__icon">
                            <Icon name="list_alt" />
                          </span>
                          <span className="forms__explorer-grid__title">
                            {form.title || t("form.untitled")}
                          </span>
                        </div>
                      </td>
                      <td className="forms__explorer-grid__meta">
                        {form.deleted_at
                          ? formatRelativeDate(form.deleted_at, i18n.language)
                          : "—"}
                      </td>
                      <td className="forms__explorer-grid__meta">
                        {form.deleted_at
                          ? t("explorer.trash.days_left", {
                              count: trashDaysLeft(form.deleted_at),
                            })
                          : "—"}
                      </td>
                      <td
                        className="forms__explorer-grid__actions"
                        onClick={(event) => event.stopPropagation()}
                      >
                        <TrashRowMenu form={form} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
        {query.hasNextPage && (
          <div className="forms__explorer__more">
            <Button
              variant="bordered"
              color="neutral"
              disabled={query.isFetchingNextPage}
              onClick={() => query.fetchNextPage()}
            >
              {t("explorer.load_more")}
            </Button>
          </div>
        )}
      </div>
    </ExplorerShell>
  );
};
