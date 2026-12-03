import { useToastProvider, VariantType } from "@gouvfr-lasuite/ui-components";
import {
  MutationCache,
  QueryCache,
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { PropsWithChildren, useState } from "react";
import { errorToString, shouldToastError } from "./APIError";

/**
 * React Query client showing a toast for unhandled query and mutation errors.
 */
export const QueryProvider = ({ children }: PropsWithChildren) => {
  const { toast } = useToastProvider();
  const [queryClient] = useState(() => {
    const onError = (error: Error, meta?: Record<string, unknown>) => {
      if (shouldToastError(error, meta)) {
        toast(errorToString(error), VariantType.ERROR);
      }
    };
    return new QueryClient({
      queryCache: new QueryCache({
        onError: (error, query) => onError(error, query.meta),
      }),
      mutationCache: new MutationCache({
        onError: (error, _variables, _context, mutation) =>
          onError(error, mutation.meta),
      }),
      defaultOptions: {
        queries: {
          retry: false,
        },
      },
    });
  });

  return (
    <QueryClientProvider client={queryClient}>
      {children}
      {process.env.NODE_ENV === "development" && (
        <ReactQueryDevtools initialIsOpen={false} />
      )}
    </QueryClientProvider>
  );
};
