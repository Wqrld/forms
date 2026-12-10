/**
 * Public settings returned by `GET /api/v1.0/config/`.
 */
export interface ApiConfig {
  DRIVE_INTEGRATION_ENABLED?: boolean;
  FRONTEND_THEME?: string | null;
  FRONTEND_HIDE_GAUFRE?: boolean;
  FRONTEND_SILENT_LOGIN_ENABLED?: boolean;
  FRONTEND_MORE_LINK?: string | null;
  FRONTEND_CSS_URL?: string | null;
  FRONTEND_JS_URL?: string | null;
}
