import { fetchAPI } from "@/features/api/fetchApi";
import { User } from "@/features/auth/types";
import { ApiConfig } from "@/features/config/types";
import { Driver } from "../Driver";

export class StandardDriver extends Driver {
  async getConfig(): Promise<ApiConfig> {
    const response = await fetchAPI(`config/`);
    return response.json();
  }

  async updateUser(payload: Partial<User> & { id: string }): Promise<User> {
    const response = await fetchAPI(`users/${payload.id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
    return response.json();
  }
}
