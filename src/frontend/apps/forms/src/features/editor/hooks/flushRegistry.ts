/** Pending debounced edits register a flusher here, so Publish can send them first. */
const flushers = new Set<() => void | Promise<unknown>>();

export const registerFlusher = (flush: () => void | Promise<unknown>) => {
  flushers.add(flush);
  return () => {
    flushers.delete(flush);
  };
};

/** Send every pending edit now (the writes are queued in order by the draft mutation scope). */
export const flushPendingEdits = async (): Promise<void> => {
  await Promise.allSettled([...flushers].map((flush) => flush()));
};
