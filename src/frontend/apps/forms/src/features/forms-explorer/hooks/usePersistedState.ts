import { useCallback, useEffect, useState } from "react";

/**
 * State kept in localStorage. The first render uses `initial` (the pages are statically
 * exported, so the server value must match), the stored value is applied right after.
 */
export const usePersistedState = <T>(
  key: string,
  initial: T,
  parse: (raw: string | null) => T,
  serialize: (value: T) => string,
): [T, (value: T) => void] => {
  const [value, setValue] = useState<T>(initial);

  useEffect(() => {
    try {
      setValue(parse(window.localStorage.getItem(key)));
    } catch {
      // Storage unavailable (private mode…): keep the default.
    }
  }, [key]);

  const update = useCallback(
    (next: T) => {
      setValue(next);
      try {
        window.localStorage.setItem(key, serialize(next));
      } catch {
        // Not persisted, still applied for this session.
      }
    },
    [key],
  );

  return [value, update];
};
