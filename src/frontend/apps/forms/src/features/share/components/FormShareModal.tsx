import {
  ShareModal,
  ShareModalCopyLinkFooter,
  useToastProvider,
  VariantType,
} from "@gouvfr-lasuite/ui-components";
import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "@/features/auth/Auth";
import { useForm } from "@/features/forms/api/hooks";
import { FormRole, LinkReach } from "@/features/forms/api/types";
import { FormListItem } from "@/features/forms/api/types";
import {
  useFormAccesses,
  useFormInvitations,
  useMutationCreateAccess,
  useMutationCreateInvitation,
  useMutationDeleteAccess,
  useMutationDeleteInvitation,
  useMutationUpdateLinkConfiguration,
  useMutationUpdateAccess,
  useMutationUpdateInvitation,
  useUserSearch,
} from "../api/hooks";
import {
  getLinkSelectOptions,
  invitableRoles,
  isEmailInvite,
  linkRoleForReach,
  ROLES,
  shareErrorMessage,
  toModalAccess,
  toModalInvitation,
  toModalUser,
} from "../utils";

const SEARCH_DEBOUNCE_MS = 500;

type FormShareModalProps = {
  isOpen: boolean;
  onClose: () => void;
  form: Pick<FormListItem, "id" | "title" | "abilities">;
  /** Opens the Send modal; omitted while the form is a draft. */
  onSend?: () => void;
};

/**
 * Share modal of a form: who can see and edit it (accesses and invitations).
 * Who can respond is a separate setting (`response_reach`), see the Settings tab.
 * The link copied by the footer is the editor link, not the respond link.
 */
export const FormShareModal = ({
  isOpen,
  onClose,
  form,
  onSend,
}: FormShareModalProps) => {
  const { t } = useTranslation();
  const { toast } = useToastProvider();
  const { user } = useAuth();
  const canView = !!form.abilities.accesses_view;
  const canManage = !!form.abilities.accesses_manage;

  const [queryValue, setQueryValue] = useState("");
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const { data: accesses } = useFormAccesses(form.id, isOpen && canView);
  const {
    data: invitations,
    hasNextPage: hasNextInvitations,
    fetchNextPage: fetchNextInvitations,
  } = useFormInvitations(form.id, isOpen && canManage);
  const { data: users, isFetching: isSearching } = useUserSearch(
    queryValue,
    form.id,
    isOpen && canManage,
  );

  const createAccess = useMutationCreateAccess(form.id);
  const updateAccess = useMutationUpdateAccess(form.id);
  const deleteAccess = useMutationDeleteAccess(form.id);
  const createInvitation = useMutationCreateInvitation(form.id);
  const updateLinkConfiguration = useMutationUpdateLinkConfiguration(form.id);
  const updateInvitation = useMutationUpdateInvitation(form.id);
  const deleteInvitation = useMutationDeleteInvitation(form.id);

  // `link_reach` and `link_role` are only on the detail (the explorer passes a list item).
  const canConfigureLink = !!form.abilities.link_configuration;
  const { data: detail } = useForm(
    isOpen && canConfigureLink ? form.id : undefined,
  );
  const linkOptions = getLinkSelectOptions(form.abilities);
  const linkReach = detail?.link_reach;
  const linkRole = detail?.link_role === "editor" ? "editor" : "reader";

  const linkReachChoices = (
    ["restricted", "authenticated", "public"] as const
  ).map((reach) => ({
    value: reach,
    label: t(`share.link.reach.${reach}`),
    subText: t(`share.link.reach_hint.${reach}`),
    isDisabled: !(reach in linkOptions),
  }));
  const linkRoleChoices = (["reader", "editor"] as const).map((role) => ({
    value: role,
    label: t(`share.link.role.${role}`),
    subText: t(`share.link.role_hint.${role}`),
    isDisabled: !(linkOptions[linkReach ?? ""] ?? []).includes(role),
  }));

  useEffect(
    () => () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    },
    [],
  );

  const roleLabel = (role: FormRole) => t(`share.roles.${role}`);
  const roleOption = (role: FormRole, isDisabled = false) => ({
    value: role,
    label: roleLabel(role),
    subText: t(`share.roles_hint.${role}`),
    isDisabled,
  });

  const invitationRoles = useMemo(
    () =>
      invitableRoles(!!form.abilities.invite_owner).map((r) => roleOption(r)),
    [form.abilities.invite_owner, t],
  );

  const modalAccesses = useMemo(
    () => (accesses ?? []).map(toModalAccess),
    [accesses],
  );
  const modalInvitations = useMemo(
    () =>
      (invitations?.pages ?? [])
        .flatMap((page) => page.results)
        .map(toModalInvitation),
    [invitations],
  );
  const ownerCount = modalAccesses.filter((a) => a.role === "owner").length;

  const showError = (error: unknown) =>
    toast(shareErrorMessage(error, t), VariantType.ERROR);

  const onSearch = (search: string) => {
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }
    if (search === "") {
      setQueryValue("");
      return;
    }
    timeoutRef.current = setTimeout(
      () => setQueryValue(search),
      SEARCH_DEBOUNCE_MS,
    );
  };

  const onInvite = async (
    picked: { id: string; email: string }[],
    role: string,
  ) => {
    const results = await Promise.allSettled(
      picked.map((person) =>
        isEmailInvite(person)
          ? createInvitation.mutateAsync({
              email: person.email,
              role: role as FormRole,
            })
          : createAccess.mutateAsync({
              userId: person.id,
              role: role as FormRole,
            }),
      ),
    );
    results.forEach((result) => {
      if (result.status === "rejected") {
        showError(result.reason);
      }
    });
  };

  const copyEditorLink = async () => {
    await navigator.clipboard.writeText(
      `${window.location.origin}/forms/${form.id}/edit`,
    );
    toast(t("share.copy_link.success"), VariantType.SUCCESS);
  };

  return (
    <ShareModal
      isOpen={isOpen}
      onClose={onClose}
      aria-label={t("share.aria_label")}
      modalTitle={t("share.title", { title: form.title || t("form.untitled") })}
      canView={canView}
      canUpdate={canManage}
      cannotViewMessage={t("share.cannot_view")}
      loading={isSearching}
      accesses={modalAccesses}
      invitations={modalInvitations}
      invitationRoles={invitationRoles}
      hasNextInvitations={!!hasNextInvitations}
      onLoadNextInvitations={() => fetchNextInvitations()}
      hasNextMembers={false}
      onSearchUsers={onSearch}
      searchUsersResult={
        queryValue === "" ? undefined : (users ?? []).map(toModalUser)
      }
      searchPlaceholder={t("share.search_placeholder")}
      onInviteUser={onInvite}
      onDeleteAccess={(access) =>
        deleteAccess.mutate(access.id, { onError: showError })
      }
      onDeleteInvitation={(invitation) =>
        deleteInvitation.mutate(invitation.id, { onError: showError })
      }
      onUpdateAccess={(access, role) => {
        if (role !== access.role) {
          updateAccess.mutate(
            { accessId: access.id, role: role as FormRole },
            { onError: showError },
          );
        }
      }}
      onUpdateInvitation={(invitation, role) => {
        if (role !== invitation.role) {
          updateInvitation.mutate(
            { invitationId: invitation.id, role: role as FormRole },
            { onError: showError },
          );
        }
      }}
      getAccessRoles={(access) =>
        ROLES.map((role) =>
          roleOption(
            role,
            !access.abilities.set_role_to.includes(role) &&
              access.role !== role,
          ),
        )
      }
      accessRoleTopMessage={(access) =>
        access.role === "owner" &&
        ownerCount === 1 &&
        access.user.id === user?.id
          ? t("share.only_owner")
          : undefined
      }
      linkSettings={canConfigureLink && !!detail}
      linkReach={linkReach}
      linkRole={linkRole}
      showLinkRole={linkReach !== undefined && linkReach !== "restricted"}
      linkReachChoices={linkReachChoices}
      linkRoleChoices={linkRoleChoices}
      onUpdateLinkReach={(value) =>
        updateLinkConfiguration.mutate(
          {
            linkReach: value as LinkReach,
            linkRole: linkRoleForReach(value, detail?.link_role, linkOptions),
          },
          { onError: showError },
        )
      }
      onUpdateLinkRole={(value) =>
        updateLinkConfiguration.mutate(
          {
            linkReach: linkReach ?? "restricted",
            linkRole: value as FormRole,
          },
          { onError: showError },
        )
      }
      outsideSearchContent={
        <>
          {canConfigureLink && (
            <p className="forms__share__link-hint">{t("share.link.hint")}</p>
          )}
          <p className="forms__share__link-hint">{t("share.link_hint")}</p>
          {onSend && (
            <p className="forms__share__link-hint">
              {t("share.send_prompt")}{" "}
              <button
                type="button"
                className="forms__send__linkbtn"
                onClick={() => {
                  onClose();
                  onSend();
                }}
              >
                {t("share.send_action")}
              </button>
            </p>
          )}
          <ShareModalCopyLinkFooter
            onCopyLink={copyEditorLink}
            onOk={onClose}
          />
        </>
      }
    />
  );
};
