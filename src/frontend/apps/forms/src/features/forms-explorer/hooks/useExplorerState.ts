import { useViewMode } from "./useExplorerView";

/** View mode of an explorer (list or trash). */
export const useExplorerState = () => {
  const [viewMode, setViewMode] = useViewMode();
  return { viewMode, setViewMode };
};
