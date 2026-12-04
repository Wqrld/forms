/** Pending debounced edits register a flusher here, so Publish can send them first. */
const flushers = new Set<() => void>();

export const registerFlusher = (flush: () => void) => {
  flushers.add(flush);
  return () => {
    flushers.delete(flush);
  };
};

/** Send every pending edit now (the writes are queued in order by the draft mutation scope). */
export const flushPendingEdits = () => {
  flushers.forEach((flush) => flush());
};
