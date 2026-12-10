export type DriveFileFormat = "xlsx" | "ods";

export type DriveLinkStatus =
  "syncing" | "active" | "error" | "paused" | "broken";

/** `GET /drive/connection/`: whether Forms may write to the Drive of the current user. */
export interface DriveConnection {
  connected: boolean;
  status: "active" | "revoked" | "error" | null;
  drive_app_url: string | null;
}

/** `GET /forms/{id}/drive-spreadsheet/`: the responses spreadsheet of a form. */
export interface DriveSpreadsheet {
  status: DriveLinkStatus;
  file_format: DriveFileFormat;
  drive_item_id: string;
  open_url: string | null;
  owner: { id: string; full_name: string; short_name: string };
  is_owner: boolean;
  dirty_since: string | null;
  last_synced_at: string | null;
  last_synced_response_count: number;
  /** A code: drive_unavailable, drive_file_locked, drive_connection_revoked… */
  last_error: string;
  created_at: string;
}
