import { DriveSpreadsheet } from "./api/types";
import { isSyncPending } from "./api/hooks";

export type SheetState =
  | "syncing"
  | "synced"
  | "locked"
  | "retrying"
  | "revoked"
  | "paused"
  | "too_large"
  | "owner_lost_access"
  | "broken";

/** What the card says about the spreadsheet, from its status and last error code. */
export const getSheetState = (sheet: DriveSpreadsheet): SheetState => {
  switch (sheet.status) {
    case "broken":
      return "broken";
    case "paused":
      if (sheet.last_error === "drive_connection_revoked") return "revoked";
      if (sheet.last_error === "drive_file_too_large") return "too_large";
      if (sheet.last_error === "drive_owner_lost_access")
        return "owner_lost_access";
      return "paused";
    case "error":
      return sheet.last_error === "drive_file_locked" ? "locked" : "retrying";
    default:
      return isSyncPending(sheet) || !sheet.last_synced_at
        ? "syncing"
        : "synced";
  }
};

/** Tone of the status line. */
export const SHEET_STATE_TONE: Record<SheetState, string> = {
  syncing: "brand",
  synced: "success",
  locked: "warning",
  retrying: "warning",
  revoked: "error",
  paused: "error",
  too_large: "error",
  owner_lost_access: "error",
  broken: "error",
};

const DRIVE_ERROR_CODES = [
  "access_denied",
  "drive_connect_failed",
  "drive_no_offline_access",
  "drive_wrong_account",
] as const;

/** Translation key of the message for a `?drive_error=` code (unknown codes: connect failed). */
export const getDriveErrorKey = (code: string) =>
  `drive.errors.${
    (DRIVE_ERROR_CODES as readonly string[]).includes(code)
      ? code
      : "drive_connect_failed"
  }`;
