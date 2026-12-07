import { APIError, errorToString } from "@/features/api/APIError";
import { FormRole } from "@/features/forms/api/types";
import { firstErrorCode } from "@/features/respond/utils/answers";
import { FormAccess, FormInvitation, ShareUser } from "./api/types";

export const ROLES: FormRole[] = ["reader", "editor", "admin", "owner"];

/** What the ui-components ShareModal needs of a user: `email` is required there. */
export type ShareModalUser = ShareUser & { email: string };

export const toModalUser = (user: ShareUser): ShareModalUser => ({
  ...user,
  email: user.email ?? "",
});

/** An access, shaped for the ShareModal. Team accesses get a pseudo user named after the team. */
export const toModalAccess = (access: FormAccess) => ({
  ...access,
  user: access.user
    ? toModalUser(access.user)
    : {
        id: `team:${access.team}`,
        email: "",
        full_name: access.team,
        short_name: access.team,
      },
  can_delete: access.abilities.destroy,
});

/** An invitation, shaped for the ShareModal, which expects the invited user. */
export const toModalInvitation = (invitation: FormInvitation) => ({
  ...invitation,
  user: {
    id: invitation.email,
    email: invitation.email,
    full_name: invitation.email,
    short_name: invitation.email,
  },
});

/**
 * The ShareModal builds a pseudo user whose id is the typed email when nobody matches the
 * search: those are invited by email, the others get an access straight away.
 */
export const isEmailInvite = (user: { id: string; email: string }) =>
  user.id === user.email;

/** Roles that can be handed out on invitations: only owners invite owners. */
export const invitableRoles = (canInviteOwner: boolean): FormRole[] =>
  ROLES.filter((role) => role !== "owner" || canInviteOwner);

const KNOWN_ERROR_CODES = [
  "invitation_email_already_registered",
  "invitation_already_exists",
  "access_already_exists",
];

/**
 * Message for the error of an invitation / access request: a translation for the known
 * codes (`share.errors.<code>`), else the detail sent by the API.
 * `t` is injected to keep this helper free of react.
 */
export const shareErrorMessage = (
  error: unknown,
  t: (key: string) => string,
): string => {
  const code =
    error instanceof APIError ? firstErrorCode(error.data) : undefined;
  if (code && KNOWN_ERROR_CODES.includes(code)) {
    return t(`share.errors.${code}`);
  }
  return errorToString(error);
};

/** `link_select_options` of the abilities: allowed link roles by link reach. */
export const getLinkSelectOptions = (
  abilities: Record<string, unknown>,
): Record<string, string[]> => {
  const options = abilities.link_select_options;
  return options && typeof options === "object"
    ? (options as Record<string, string[]>)
    : {};
};

/** The role to send with a reach: none for restricted, else the current one among the allowed. */
export const linkRoleForReach = (
  reach: string,
  current: string | undefined,
  options: Record<string, string[]>,
): "reader" | "editor" | undefined => {
  const allowed = options[reach] ?? [];
  if (allowed.length === 0) {
    return undefined;
  }
  return (allowed.includes(current ?? "") ? current : allowed[0]) as
    "reader" | "editor";
};
