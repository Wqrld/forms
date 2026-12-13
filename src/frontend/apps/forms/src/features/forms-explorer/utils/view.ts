export type ViewMode = "list" | "grid";

export const VIEW_MODE_KEY = "forms:explorer:view";

/** Anything but "grid" falls back on the list, so a stale or tampered value is harmless. */
export const parseViewMode = (value: string | null): ViewMode =>
  value === "grid" ? "grid" : "list";
