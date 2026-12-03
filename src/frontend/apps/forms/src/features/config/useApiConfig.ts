import { useQuery } from "@tanstack/react-query";
import { getDriver } from "./Config";

export function useApiConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: () => getDriver().getConfig(),
    staleTime: 1000,
  });
}
