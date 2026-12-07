import { APIError } from "@/features/api/APIError";
import { FormAccess, FormInvitation } from "../api/types";
import {
  invitableRoles,
  isEmailInvite,
  shareErrorMessage,
  toModalAccess,
  toModalInvitation,
  toModalUser,
} from "../utils";

const access = (overrides: Partial<FormAccess> = {}): FormAccess => ({
  id: "a1",
  user: { id: "u1", full_name: "Marie Dupont", short_name: "Marie" },
  team: "",
  role: "editor",
  abilities: {
    destroy: true,
    update: true,
    partial_update: true,
    retrieve: true,
    set_role_to: ["reader", "editor", "admin"],
  },
  ...overrides,
});

describe("share helpers", () => {
  it("gives light users (no email) an empty email for the modal", () => {
    expect(
      toModalUser({ id: "u", full_name: "A", short_name: "A" }).email,
    ).toBe("");
  });

  it("maps accesses, with the destroy ability as can_delete", () => {
    const mapped = toModalAccess(
      access({ abilities: { ...access().abilities, destroy: false } }),
    );
    expect(mapped.can_delete).toBe(false);
    expect(mapped.user.id).toBe("u1");
  });

  it("maps a team access to a pseudo user named after the team", () => {
    const mapped = toModalAccess(access({ user: null, team: "staff" }));
    expect(mapped.user.full_name).toBe("staff");
  });

  it("maps invitations to a pseudo user holding the email", () => {
    const invitation: FormInvitation = {
      id: "i1",
      email: "new@example.org",
      role: "reader",
      created_at: "2026-01-01T00:00:00Z",
      is_expired: false,
      abilities: {
        destroy: true,
        update: true,
        partial_update: true,
        retrieve: true,
      },
    };
    expect(toModalInvitation(invitation).user.email).toBe("new@example.org");
  });

  it("tells email invitations from known users", () => {
    expect(isEmailInvite({ id: "a@example.org", email: "a@example.org" })).toBe(
      true,
    );
    expect(isEmailInvite({ id: "uuid", email: "a@example.org" })).toBe(false);
  });

  it("only offers the owner role to owners", () => {
    expect(invitableRoles(false)).toEqual(["reader", "editor", "admin"]);
    expect(invitableRoles(true)).toContain("owner");
  });

  it("translates known error codes and falls back to the API detail", () => {
    const t = (key: string) => `t:${key}`;
    const known = new APIError(400, {
      errors: [
        {
          code: "invitation_email_already_registered",
          detail: "x",
          attr: "email",
        },
      ],
    });
    expect(shareErrorMessage(known, t)).toBe(
      "t:share.errors.invitation_email_already_registered",
    );
    const other = new APIError(400, {
      errors: [
        { code: "invalid", detail: "Enter a valid email.", attr: "email" },
      ],
    });
    expect(shareErrorMessage(other, t)).toBe("Enter a valid email.");
  });
});
