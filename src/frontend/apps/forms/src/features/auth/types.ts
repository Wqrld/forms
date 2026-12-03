/**
 * Represents the authenticated user retrieved from `users/me/`.
 */
export interface User {
  id: string;
  email: string;
  full_name: string | null;
  short_name: string | null;
  language: string | null;
}
