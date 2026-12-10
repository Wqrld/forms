import {
  INFO_PANEL_KEY,
  parseInfoOpen,
  parseViewMode,
  VIEW_MODE_KEY,
  ViewMode,
} from "../utils/view";
import { usePersistedState } from "./usePersistedState";

export const useViewMode = () =>
  usePersistedState<ViewMode>(
    VIEW_MODE_KEY,
    "list",
    parseViewMode,
    (mode) => mode,
  );

export const useInfoPanelOpen = () =>
  usePersistedState<boolean>(INFO_PANEL_KEY, false, parseInfoOpen, (open) =>
    open ? "1" : "0",
  );
