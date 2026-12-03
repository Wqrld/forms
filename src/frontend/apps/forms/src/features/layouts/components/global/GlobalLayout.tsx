import { Auth } from "@/features/auth/Auth";

/**
 * Provides the global contexts that need the config (auth).
 */
export const GlobalLayout = ({ children }: { children: React.ReactNode }) => {
  return <Auth>{children}</Auth>;
};
