/** CSS class set on `<body>` in embed mode, so the host page shows through. */
export const EMBED_BODY_CLASS = "forms__embed";

/**
 * Whether the respond page runs inside an iframe of a host page: `?embed=1` (or `true`).
 * Takes the raw value of the `embed` query parameter.
 */
export const isEmbedMode = (value: string | string[] | undefined): boolean => {
  const first = Array.isArray(value) ? value[0] : value;
  return first === "1" || first === "true";
};
