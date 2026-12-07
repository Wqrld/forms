import { FormRole } from "@/features/forms/api/types";

/** A user as returned by the accesses and the search (`email` is absent from the light list). */
export type ShareUser = {
  id: string;
  email?: string;
  full_name: string;
  short_name: string;
};

export type FormAccess = {
  id: string;
  user: ShareUser | null;
  team: string;
  role: FormRole;
  abilities: {
    destroy: boolean;
    update: boolean;
    partial_update: boolean;
    retrieve: boolean;
    set_role_to: FormRole[];
  };
};

export type FormInvitation = {
  id: string;
  email: string;
  role: FormRole;
  created_at: string;
  is_expired: boolean;
  abilities: {
    destroy: boolean;
    update: boolean;
    partial_update: boolean;
    retrieve: boolean;
  };
};

/** Minimum length of a user search, the backend answers `[]` below. */
export const USER_SEARCH_MIN_LENGTH = 5;
