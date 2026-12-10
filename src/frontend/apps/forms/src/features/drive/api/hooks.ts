import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as api from "./driveApi";
import { DriveFileFormat, DriveSpreadsheet } from "./types";

export const driveKeys = {
  connection: ["drive", "connection"] as const,
  spreadsheet: (formId: string) => ["drive", "spreadsheet", formId] as const,
};

/** Poll while the file is being written, so the card turns "Synced" by itself. */
export const SYNC_POLL_INTERVAL = 2000;

export const isSyncPending = (sheet: DriveSpreadsheet | null | undefined) =>
  !!sheet &&
  (sheet.status === "syncing" ||
    ((sheet.status === "active" || sheet.status === "error") &&
      !!sheet.dirty_since));

export const useDriveConnection = (enabled = true) =>
  useQuery({
    queryKey: driveKeys.connection,
    queryFn: api.getDriveConnection,
    enabled,
  });

export const useDriveSpreadsheet = (formId: string, enabled = true) =>
  useQuery({
    queryKey: driveKeys.spreadsheet(formId),
    queryFn: () => api.getDriveSpreadsheet(formId),
    enabled,
    refetchInterval: (query) =>
      isSyncPending(query.state.data) ? SYNC_POLL_INTERVAL : false,
  });

const useSetSpreadsheet = (formId: string) => {
  const queryClient = useQueryClient();
  return (data: DriveSpreadsheet | null) =>
    queryClient.setQueryData(driveKeys.spreadsheet(formId), data);
};

export const useMutationCreateDriveSpreadsheet = (formId: string) => {
  const setSpreadsheet = useSetSpreadsheet(formId);
  return useMutation({
    mutationFn: (fileFormat: DriveFileFormat) =>
      api.createDriveSpreadsheet(formId, fileFormat),
    onSuccess: setSpreadsheet,
  });
};

export const useMutationSyncDriveSpreadsheet = (formId: string) => {
  const setSpreadsheet = useSetSpreadsheet(formId);
  return useMutation({
    mutationFn: () => api.syncDriveSpreadsheet(formId),
    onSuccess: setSpreadsheet,
  });
};

export const useMutationUnlinkDriveSpreadsheet = (formId: string) => {
  const setSpreadsheet = useSetSpreadsheet(formId);
  return useMutation({
    mutationFn: () => api.unlinkDriveSpreadsheet(formId),
    onSuccess: () => setSpreadsheet(null),
  });
};
