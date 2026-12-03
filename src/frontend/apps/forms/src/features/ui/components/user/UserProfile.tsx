import { UserMenu } from "@gouvfr-lasuite/ui-components";
import { logout, useAuth } from "@/features/auth/Auth";
import { LoginButton } from "@/features/auth/components/LoginButton";

export const UserProfile = () => {
  const { user } = useAuth();

  if (!user) {
    return <LoginButton />;
  }

  return (
    <UserMenu
      user={{ full_name: user.full_name ?? undefined, email: user.email }}
      logout={logout}
    />
  );
};
