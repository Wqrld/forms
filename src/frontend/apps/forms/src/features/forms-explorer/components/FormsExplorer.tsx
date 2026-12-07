import {
  Button,
  DropdownMenu,
  Input,
  Spinner,
  useModals,
} from "@gouvfr-lasuite/ui-components";
import Link from "next/link";
import { useRouter } from "next/router";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  flattenForms,
  useForms,
  useMutationDeleteForm,
  useMutationDuplicateForm,
  useMutationFavoriteForm,
} from "@/features/forms/api/hooks";
import { FormListItem } from "@/features/forms/api/types";
import { FormShareModal } from "@/features/share/components/FormShareModal";
import { FormSendModal } from "@/features/send/components/FormSendModal";
import { formatRelativeDate } from "@/features/forms/utils/date";
import { useExplorerScope } from "../hooks/useExplorerScope";
import { FormsExplorerEmpty } from "./FormsExplorerEmpty";
import { TrashList } from "./TrashList";
import { FormStatusBadge } from "./FormStatusBadge";

const Icon = ({ name }: { name: string }) => (
  <span className="material-icons" aria-hidden="true">
    {name}
  </span>
);

const FormRowMenu = ({ form }: { form: FormListItem }) => {
  const { t } = useTranslation();
  const router = useRouter();
  const modals = useModals();
  const [isOpen, setIsOpen] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [sendOpen, setSendOpen] = useState(false);
  const duplicate = useMutationDuplicateForm();
  const favorite = useMutationFavoriteForm();
  const remove = useMutationDeleteForm();

  const onDelete = async () => {
    const decision = await modals.deleteConfirmationModal({
      title: t("explorer.delete.title"),
      children: t("explorer.delete.description", { title: form.title }),
    });
    if (decision === "delete") {
      remove.mutate(form.id);
    }
  };

  return (
    <>
      <DropdownMenu
        isOpen={isOpen}
        onOpenChange={setIsOpen}
        options={[
          {
            label: t("explorer.actions.open"),
            icon: <Icon name="edit" />,
            callback: () => router.push(`/forms/${form.id}/edit`),
          },
          {
            label: t("explorer.actions.send"),
            icon: <Icon name="send" />,
            isHidden: form.status === "draft",
            callback: () => setSendOpen(true),
          },
          {
            label: t("explorer.actions.share"),
            icon: <Icon name="person_add" />,
            isHidden: !form.abilities.accesses_view,
            callback: () => setShareOpen(true),
          },
          {
            label: t("explorer.actions.duplicate"),
            icon: <Icon name="content_copy" />,
            isHidden: !form.abilities.duplicate,
            callback: () =>
              duplicate.mutate(form.id, {
                onSuccess: (copy) => router.push(`/forms/${copy.id}/edit`),
              }),
          },
          {
            label: form.is_favorite
              ? t("explorer.actions.unfavorite")
              : t("explorer.actions.favorite"),
            icon: <Icon name={form.is_favorite ? "star" : "star_border"} />,
            isHidden: !form.abilities.favorite,
            callback: () =>
              favorite.mutate({ id: form.id, favorite: !form.is_favorite }),
          },
          { type: "separator" },
          {
            label: t("explorer.actions.delete"),
            icon: <Icon name="delete" />,
            variant: "danger",
            isHidden: !form.abilities.destroy,
            callback: onDelete,
          },
        ]}
      >
        <Button
          variant="tertiary"
          color="neutral"
          size="small"
          aria-label={t("explorer.actions.label", { title: form.title })}
          icon={<Icon name="more_horiz" />}
          onClick={() => setIsOpen((open) => !open)}
        />
      </DropdownMenu>
      {sendOpen && (
        <FormSendModal
          isOpen
          onClose={() => setSendOpen(false)}
          formId={form.id}
        />
      )}
      {shareOpen && (
        <FormShareModal
          isOpen
          onClose={() => setShareOpen(false)}
          form={form}
        />
      )}
    </>
  );
};

const FormRow = ({ form }: { form: FormListItem }) => {
  const { t, i18n } = useTranslation();
  return (
    <tr className="forms__explorer-grid__row">
      <td>
        <div className="forms__explorer-grid__name">
          <span className="forms__explorer-grid__icon">
            <Icon name="list_alt" />
          </span>
          <Link href={`/forms/${form.id}/edit`}>
            {form.title || t("form.untitled")}
          </Link>
          {form.is_favorite && (
            <span
              className="material-icons forms__explorer-grid__fav"
              aria-label={t("explorer.actions.favorite")}
            >
              star
            </span>
          )}
        </div>
      </td>
      <td>
        <FormStatusBadge form={form} />
      </td>
      <td className="forms__explorer-grid__num">
        {form.response_count || "—"}
      </td>
      <td className="forms__explorer-grid__meta">
        {formatRelativeDate(form.updated_at, i18n.language)}
      </td>
      <td className="forms__explorer-grid__actions">
        <FormRowMenu form={form} />
      </td>
    </tr>
  );
};

const SEARCH_DEBOUNCE_MS = 300;

/** Form list of the current user, for the scope selected in the left panel. */
export const FormsExplorer = () => {
  const { t } = useTranslation();
  const scope = useExplorerScope();
  const { isReady } = useRouter();
  const [input, setInput] = useState("");
  const [title, setTitle] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => setTitle(input.trim()), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [input]);

  const isTrash = scope === "trash";
  // The scope is read from the URL, which is only known once the router is ready.
  const query = useForms(
    isTrash ? "mine" : scope,
    { title },
    isReady && !isTrash,
  );
  const forms = flattenForms(query.data);
  const count = query.data?.pages[0]?.count ?? 0;

  if (isTrash) {
    return <TrashList />;
  }

  return (
    <div className="forms__explorer">
      <div className="forms__explorer__head">
        <h1 className="forms__explorer__title">
          {t(`explorer.scope.${scope}`)}
        </h1>
        {query.data && (
          <span className="forms__explorer__count">
            {t("explorer.count", { count })}
          </span>
        )}
      </div>
      <div className="forms__explorer__search">
        <Input
          label={t("explorer.search.label")}
          hideLabel
          placeholder={t("explorer.search.placeholder")}
          type="search"
          value={input}
          onChange={(event) => setInput(event.target.value)}
        />
      </div>
      <div className="forms__explorer__card">
        {query.isLoading || !isReady ? (
          <div className="forms__explorer__loading">
            <Spinner />
          </div>
        ) : forms.length === 0 ? (
          title ? (
            <div className="forms__explorer-empty">
              <span className="material-icons" aria-hidden="true">
                search_off
              </span>
              <strong>{t("explorer.search.empty")}</strong>
            </div>
          ) : (
            <FormsExplorerEmpty showCreate={scope === "mine"} />
          )
        ) : (
          <div className="forms__explorer-grid__wrap">
            <table className="forms__explorer-grid">
              <thead>
                <tr>
                  <th>{t("explorer.columns.name")}</th>
                  <th>{t("explorer.columns.status")}</th>
                  <th className="forms__explorer-grid__num">
                    {t("explorer.columns.responses")}
                  </th>
                  <th>{t("explorer.columns.modified")}</th>
                  <th>
                    <span className="forms__visually-hidden">
                      {t("explorer.columns.actions")}
                    </span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {forms.map((form) => (
                  <FormRow key={form.id} form={form} />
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
  );
};
