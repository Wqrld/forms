import { Form } from "@/features/forms/api/types";

/** Keys of the hidden columns: those of the current settings, then any other found in rows. */
export const hiddenColumns = (
  form: Pick<Form, "settings">,
  rows: { hidden_values?: Record<string, string> }[],
): string[] => {
  const current = form.settings.hidden_fields;
  const keys = Array.isArray(current) ? (current as string[]) : [];
  const extra = new Set<string>();
  for (const row of rows) {
    for (const key of Object.keys(row.hidden_values ?? {})) {
      if (!keys.includes(key)) {
        extra.add(key);
      }
    }
  }
  return [...keys, ...[...extra].sort()];
};
