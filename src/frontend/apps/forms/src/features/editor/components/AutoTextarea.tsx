import { TextareaHTMLAttributes, useEffect, useRef } from "react";

/** Borderless textarea growing with its content. */
export const AutoTextarea = ({
  value,
  selectOnMount,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & {
  value: string;
  /** Focus the field and select its text when it first renders. */
  selectOnMount?: boolean;
}) => {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    if (selectOnMount) {
      ref.current?.focus();
      ref.current?.select();
    }
    // Only on mount.
  }, []);
  useEffect(() => {
    const el = ref.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = `${el.scrollHeight}px`;
    }
  }, [value]);
  return <textarea ref={ref} rows={1} value={value} {...props} />;
};
