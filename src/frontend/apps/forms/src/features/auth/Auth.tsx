import React, { PropsWithChildren, useEffect, useState } from "react";

import { fetchAPI } from "@/features/api/fetchApi";
import { User } from "@/features/auth/types";
import { baseApiUrl } from "@/features/api/utils";
import { APIError } from "@/features/api/APIError";
import { SpinnerPage } from "@/features/ui/components/spinner/SpinnerPage";
import { useConfig } from "@/features/config/ConfigProvider";
import { attemptSilentLogin, canAttemptSilentLogin } from "./silentLogin";
import { authUrl } from "./authUrl";

export const logout = () => {
  window.location.replace(new URL("logout/", baseApiUrl()).href);
};

export const login = (returnTo?: string) => {
  window.location.replace(authUrl({ returnTo }).href);
};

interface AuthContextInterface {
  user?: User | null;
  refreshUser?: () => Promise<void>;
}

export const AuthContext = React.createContext<AuthContextInterface>({});

export const useAuth = () => React.useContext(AuthContext);

export const Auth = ({ children }: PropsWithChildren) => {
  const [user, setUser] = useState<User | null>();
  const { config } = useConfig();

  const init = async () => {
    try {
      const response = await fetchAPI(`users/me/`, undefined, {
        redirectOn40x: false,
      });
      setUser((await response.json()) as User);
    } catch (error) {
      if (
        config.FRONTEND_SILENT_LOGIN_ENABLED &&
        error instanceof APIError &&
        error.code === 401 &&
        canAttemptSilentLogin()
      ) {
        attemptSilentLogin(30);
        return;
      }
      setUser(null);
    }
  };

  useEffect(() => {
    void init();
  }, []);

  if (user === undefined) {
    return <SpinnerPage />;
  }

  return (
    <AuthContext.Provider value={{ user, refreshUser: init }}>
      {children}
    </AuthContext.Provider>
  );
};
