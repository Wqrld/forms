export type ViewMode = "list" | "grid";

export const VIEW_MODE_KEY = "forms:explorer:view";
export const INFO_PANEL_KEY = "forms:explorer:info";

/** Anything but "grid" falls back on the list, so a stale or tampered value is harmless. */
export const parseViewMode = (value: string | null): ViewMode =>
  value === "grid" ? "grid" : "list";

/** The info panel is closed unless explicitly stored as open. */
export const parseInfoOpen = (value: string | null): boolean => value === "1";

/** The form of the selection, or null once it left the list (scope change, search, delete). */
export const findSelected = <T extends { id: string }>(
  items: T[],
  selectedId: string | null,
): T | null =>
  selectedId ? (items.find((item) => item.id === selectedId) ?? null) : null;

/** Sharing line of the info panel: the owner is not counted among the people. */
export const countCollaborators = (
  accesses: { role: string }[] | undefined,
): number => (accesses ?? []).filter((a) => a.role !== "owner").length;
