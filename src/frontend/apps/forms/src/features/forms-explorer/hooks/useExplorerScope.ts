import { useRouter } from "next/router";
import { FormScope } from "@/features/forms/api/types";

/** The list scopes of the API plus the trash view, which has its own endpoint. */
export type ExplorerScope = FormScope | "trash";

export const SCOPES: ExplorerScope[] = [
  "mine",
  "shared",
  "recent",
  "favorites",
  "trash",
];

/** Scope of the explorer, read from `/forms?scope=…` (default: mine). */
export const useExplorerScope = (): ExplorerScope => {
  const { query } = useRouter();
  const scope = Array.isArray(query.scope) ? query.scope[0] : query.scope;
  return SCOPES.includes(scope as ExplorerScope)
    ? (scope as ExplorerScope)
    : "mine";
};
