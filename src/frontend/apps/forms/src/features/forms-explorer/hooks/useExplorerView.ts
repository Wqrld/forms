import { parseViewMode, VIEW_MODE_KEY, ViewMode } from "../utils/view";
import { usePersistedState } from "./usePersistedState";

export const useViewMode = () =>
  usePersistedState<ViewMode>(
    VIEW_MODE_KEY,
    "list",
    parseViewMode,
    (mode) => mode,
  );
