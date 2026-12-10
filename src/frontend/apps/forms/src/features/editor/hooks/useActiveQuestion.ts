import { useEffect, useMemo, useRef, useState } from "react";
import { pickActiveId } from "../utils/outline";

/** Header + tabs of the form page stay on top of the scrolling area: ignore what they cover. */
const TOP_MARGIN = "-130px";

/**
 * Id of the question block currently in the upper part of the viewport (IntersectionObserver on
 * the `[data-question-id]` blocks), preferring the selected block while it is in view.
 */
export const useActiveQuestion = (
  ids: string[],
  selectedId: string | null,
): string | null => {
  const [visible, setVisible] = useState<ReadonlySet<string>>(new Set());
  const [active, setActive] = useState<string | null>(null);
  const key = ids.join(",");
  const order = useMemo(() => ids, [key]);
  const seen = useRef(new Set<string>());

  useEffect(() => {
    seen.current = new Set();
    setVisible(new Set());
    if (typeof IntersectionObserver === "undefined") {
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          const id = (entry.target as HTMLElement).dataset.questionId;
          if (!id) {
            continue;
          }
          if (entry.isIntersecting) {
            seen.current.add(id);
          } else {
            seen.current.delete(id);
          }
        }
        setVisible(new Set(seen.current));
      },
      { rootMargin: `${TOP_MARGIN} 0px 0px 0px` },
    );
    document
      .querySelectorAll<HTMLElement>("[data-question-id]")
      .forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, [order]);

  useEffect(() => {
    setActive((previous) => pickActiveId(order, visible, selectedId, previous));
  }, [order, visible, selectedId]);

  return active;
};
