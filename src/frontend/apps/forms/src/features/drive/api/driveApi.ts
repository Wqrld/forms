import { APIError } from "@/features/api/APIError";
import { baseApiUrl } from "@/features/api/utils";
import { fetchAPI } from "@/features/api/fetchApi";
import { DriveConnection, DriveFileFormat, DriveSpreadsheet } from "./types";

export const getDriveConnection = async (): Promise<DriveConnection> => {
  const response = await fetchAPI("drive/connection/");
  return response.json();
};

/** Where the browser goes to connect Drive; it comes back to `returnTo`. */
export const getDriveConnectUrl = (returnTo: string) =>
  `${baseApiUrl()}drive/connect/?returnTo=${encodeURIComponent(returnTo)}`;

/** The spreadsheet of the form, or null when it has none. */
export const getDriveSpreadsheet = async (
  formId: string,
): Promise<DriveSpreadsheet | null> => {
  try {
    const response = await fetchAPI(`forms/${formId}/drive-spreadsheet/`);
    return await response.json();
  } catch (error) {
    if (error instanceof APIError && error.code === 404) {
      return null;
    }
    throw error;
  }
};

export const createDriveSpreadsheet = async (
  formId: string,
  fileFormat: DriveFileFormat,
): Promise<DriveSpreadsheet> => {
  const response = await fetchAPI(`forms/${formId}/drive-spreadsheet/`, {
    method: "POST",
    body: JSON.stringify({ file_format: fileFormat }),
  });
  return response.json();
};

export const syncDriveSpreadsheet = async (
  formId: string,
): Promise<DriveSpreadsheet> => {
  const response = await fetchAPI(`forms/${formId}/drive-spreadsheet/sync/`, {
    method: "POST",
  });
  return response.json();
};

export const unlinkDriveSpreadsheet = async (formId: string) => {
  await fetchAPI(`forms/${formId}/drive-spreadsheet/`, { method: "DELETE" });
};
