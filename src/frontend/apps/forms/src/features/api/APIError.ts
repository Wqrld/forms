import i18n from "@/features/i18n/initI18n";

export class APIError extends Error {
  data?: unknown;
  code: number;

  constructor(code: number, data?: unknown) {
    super();
    this.data = data;
    this.code = code;
  }
}

export const errorToString = (error: unknown): string => {
  if (typeof error === "string") {
    return error;
  }

  if (error instanceof APIError && error.data) {
    const data = error.data as Record<string, unknown> | string;
    if (typeof data === "string") {
      return data;
    }

    const errors = data.errors;
    if (Array.isArray(errors) && errors.length > 0) {
      return errors[0].detail;
    }

    /**
     * Handles DRF field errors like:
     *
     * "title": [
     *   "The title field is required."
     *  ]
     */
    return Object.values(data)
      .map((value) => `${value}`)
      .join("\n");
  }

  // Never show technical messages to the user.
  return i18n.t("api.error.unexpected");
};

/**
 * 401/403 are handled by redirecting to the 401/403 pages, a toast just before
 * the redirect would feel buggy. Queries can opt out with `meta.noGlobalError`.
 */
export const shouldToastError = (
  error: Error,
  meta?: Record<string, unknown>,
) => {
  if (meta?.noGlobalError) {
    return false;
  }
  if (error instanceof APIError) {
    if (error.code === 401) {
      return false;
    }
    // Draft conflicts are handled by the editor, which reloads the form.
    if (error.code === 412) {
      return false;
    }
    if (error.code === 403 && !meta?.showErrorOn403) {
      return false;
    }
  }
  return true;
};
