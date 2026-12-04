import { registerFlusher } from "./flushRegistry";
import { useCallback, useEffect, useRef, useState } from "react";

export const SAVE_DELAY_MS = 800;

/**
 * Local copy of a server value, saved `delay` ms after the last change. The server value only
 * overwrites the local one when no edit is pending, so a cache refresh never clobbers typing.
 */
export const useDebouncedField = (
  serverValue: string,
  save: (value: string) => void,
  delay = SAVE_DELAY_MS,
): [string, (value: string) => void, () => void, (value: string) => void] => {
  const [value, setValue] = useState(serverValue);
  const dirty = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const latest = useRef(value);
  const saveRef = useRef(save);
  saveRef.current = save;

  useEffect(() => {
    if (!dirty.current) {
      setValue(serverValue);
      latest.current = serverValue;
    }
  }, [serverValue]);

  const flush = useCallback(() => {
    clearTimeout(timer.current);
    if (dirty.current) {
      dirty.current = false;
      saveRef.current(latest.current);
    }
  }, []);

  const change = useCallback(
    (next: string) => {
      setValue(next);
      latest.current = next;
      dirty.current = true;
      clearTimeout(timer.current);
      timer.current = setTimeout(flush, delay);
    },
    [delay, flush],
  );

  /** Drop the pending edit and show `next` (e.g. restore the saved value). */
  const reset = useCallback((next: string) => {
    clearTimeout(timer.current);
    dirty.current = false;
    latest.current = next;
    setValue(next);
  }, []);

  useEffect(() => registerFlusher(flush), [flush]);

  // Do not lose a pending edit when leaving the page.
  useEffect(() => flush, [flush]);

  return [value, change, flush, reset];
};
