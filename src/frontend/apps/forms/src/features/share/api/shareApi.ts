import { fetchAPI } from "@/features/api/fetchApi";
import {
  Form,
  FormRole,
  LinkReach,
  Paginated,
} from "@/features/forms/api/types";
import { FormAccess, FormInvitation, ShareUser } from "./types";

const json = (body: unknown) => JSON.stringify(body);

export const getAccesses = async (formId: string): Promise<FormAccess[]> => {
  const response = await fetchAPI(`forms/${formId}/accesses/`);
  return response.json();
};

export const createAccess = async (
  formId: string,
  userId: string,
  role: FormRole,
): Promise<FormAccess> => {
  const response = await fetchAPI(`forms/${formId}/accesses/`, {
    method: "POST",
    body: json({ user_id: userId, role }),
  });
  return response.json();
};

export const updateAccess = async (
  formId: string,
  accessId: string,
  role: FormRole,
): Promise<FormAccess> => {
  const response = await fetchAPI(`forms/${formId}/accesses/${accessId}/`, {
    method: "PATCH",
    body: json({ role }),
  });
  return response.json();
};

export const deleteAccess = async (formId: string, accessId: string) => {
  await fetchAPI(`forms/${formId}/accesses/${accessId}/`, { method: "DELETE" });
};

export const getInvitations = async (
  formId: string,
  page = 1,
): Promise<Paginated<FormInvitation>> => {
  const response = await fetchAPI(`forms/${formId}/invitations/`, {
    params: { page },
  });
  return response.json();
};

export const createInvitation = async (
  formId: string,
  email: string,
  role: FormRole,
): Promise<FormInvitation> => {
  const response = await fetchAPI(`forms/${formId}/invitations/`, {
    method: "POST",
    body: json({ email, role }),
  });
  return response.json();
};

export const updateInvitation = async (
  formId: string,
  invitationId: string,
  role: FormRole,
): Promise<FormInvitation> => {
  const response = await fetchAPI(
    `forms/${formId}/invitations/${invitationId}/`,
    { method: "PATCH", body: json({ role }) },
  );
  return response.json();
};

export const deleteInvitation = async (
  formId: string,
  invitationId: string,
) => {
  await fetchAPI(`forms/${formId}/invitations/${invitationId}/`, {
    method: "DELETE",
  });
};

/** Users matching `q` (at least 5 characters), without those already having an access. */
export const searchUsers = async (
  q: string,
  formId: string,
): Promise<ShareUser[]> => {
  const response = await fetchAPI("users/", {
    params: { q, form_id: formId },
  });
  return response.json();
};

/** Who the collaborators link lets in, and as what (not who can respond). */
export const updateLinkConfiguration = async (
  formId: string,
  linkReach: LinkReach,
  linkRole?: FormRole,
): Promise<Pick<Form, "link_reach" | "link_role">> => {
  const response = await fetchAPI(`forms/${formId}/link-configuration/`, {
    method: "PUT",
    body: json({ link_reach: linkReach, link_role: linkRole ?? null }),
  });
  return response.json();
};
