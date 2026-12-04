import { useRouter } from "next/router";
import { FormScope } from "@/features/forms/api/types";

export const SCOPES: FormScope[] = ["mine", "shared", "recent", "favorites"];

/** Scope of the explorer, read from `/forms?scope=…` (default: mine). */
export const useExplorerScope = (): FormScope => {
  const { query } = useRouter();
  const scope = Array.isArray(query.scope) ? query.scope[0] : query.scope;
  return SCOPES.includes(scope as FormScope) ? (scope as FormScope) : "mine";
};
