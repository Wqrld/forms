import { useState } from "react";
import { useInfoPanelOpen, useViewMode } from "./useExplorerView";

/** View mode, info panel and selection of an explorer (list or trash). */
export const useExplorerState = () => {
  const [viewMode, setViewMode] = useViewMode();
  const [infoOpen, setInfoOpen] = useInfoPanelOpen();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  return {
    viewMode,
    setViewMode,
    infoOpen,
    setInfoOpen,
    selectedId,
    setSelectedId,
  };
};
