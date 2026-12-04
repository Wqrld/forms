import { TextareaHTMLAttributes, useEffect, useRef } from "react";

/** Borderless textarea growing with its content. */
export const AutoTextarea = ({
  value,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { value: string }) => {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = `${el.scrollHeight}px`;
    }
  }, [value]);
  return <textarea ref={ref} rows={1} value={value} {...props} />;
};
