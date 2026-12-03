import { User } from "@/features/auth/types";
import { ApiConfig } from "@/features/config/types";

/**
 * Data access interface of the app. `StandardDriver` talks to the Forms API;
 * other implementations can back tests or demos.
 */
export abstract class Driver {
  abstract getConfig(): Promise<ApiConfig>;
  abstract updateUser(payload: Partial<User> & { id: string }): Promise<User>;
}
