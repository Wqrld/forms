import { isSyncPending } from "../api/hooks";
import { DriveSpreadsheet } from "../api/types";
import { getDriveErrorKey, getSheetState } from "../utils";

const sheet = (overrides: Partial<DriveSpreadsheet>): DriveSpreadsheet => ({
  status: "active",
  file_format: "xlsx",
  drive_item_id: "item",
  open_url: "https://drive.example.org/explorer/items/files/item",
  owner: { id: "u", full_name: "Ann", short_name: "Ann" },
  is_owner: true,
  dirty_since: null,
  last_synced_at: "2026-12-10T10:00:00Z",
  last_synced_response_count: 1,
  last_error: "",
  created_at: "2026-12-10T09:00:00Z",
  ...overrides,
});

describe("getSheetState", () => {
  it("maps the status and the error code", () => {
    expect(getSheetState(sheet({}))).toBe("synced");
    expect(getSheetState(sheet({ status: "syncing" }))).toBe("syncing");
    expect(getSheetState(sheet({ last_synced_at: null }))).toBe("syncing");
    expect(getSheetState(sheet({ dirty_since: "2026-12-10T10:01:00Z" }))).toBe(
      "syncing",
    );
    expect(
      getSheetState(
        sheet({ status: "error", last_error: "drive_file_locked" }),
      ),
    ).toBe("locked");
    expect(
      getSheetState(
        sheet({ status: "error", last_error: "drive_unavailable" }),
      ),
    ).toBe("retrying");
    expect(
      getSheetState(
        sheet({ status: "paused", last_error: "drive_connection_revoked" }),
      ),
    ).toBe("revoked");
    expect(
      getSheetState(
        sheet({ status: "paused", last_error: "drive_file_too_large" }),
      ),
    ).toBe("too_large");
    expect(
      getSheetState(
        sheet({ status: "paused", last_error: "drive_owner_lost_access" }),
      ),
    ).toBe("owner_lost_access");
    expect(
      getSheetState(
        sheet({ status: "paused", last_error: "drive_unavailable" }),
      ),
    ).toBe("paused");
    expect(getSheetState(sheet({ status: "broken" }))).toBe("broken");
  });
});

describe("isSyncPending", () => {
  it("polls only while a write is expected", () => {
    expect(isSyncPending(null)).toBe(false);
    expect(isSyncPending(sheet({}))).toBe(false);
    expect(isSyncPending(sheet({ status: "syncing" }))).toBe(true);
    expect(isSyncPending(sheet({ dirty_since: "2026-12-10T10:01:00Z" }))).toBe(
      true,
    );
    expect(
      isSyncPending(
        sheet({ status: "paused", dirty_since: "2026-12-10T10:01:00Z" }),
      ),
    ).toBe(false);
  });
});

describe("getDriveErrorKey", () => {
  it("maps the known codes", () => {
    expect(getDriveErrorKey("drive_wrong_account")).toBe(
      "drive.errors.drive_wrong_account",
    );
    expect(getDriveErrorKey("access_denied")).toBe(
      "drive.errors.access_denied",
    );
  });

  it("falls back to the connect failed message", () => {
    expect(getDriveErrorKey("whatever")).toBe(
      "drive.errors.drive_connect_failed",
    );
  });
});
