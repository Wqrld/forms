export const EMBED_DEFAULT_WIDTH = 640;
export const EMBED_DEFAULT_HEIGHT = 900;
export const EMBED_MIN_SIZE = 100;
export const EMBED_MAX_SIZE = 5000;

/** Public respond URL of a form: `{origin}/f/{slug}`. */
export const respondUrl = (origin: string, slug: string): string =>
  `${origin}/f/${encodeURIComponent(slug)}`;

/** Keeps an iframe dimension an integer within sane bounds; falls back on the default. */
export const clampDimension = (value: string | number, fallback: number) => {
  const parsed = typeof value === "number" ? value : parseInt(value, 10);
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.min(EMBED_MAX_SIZE, Math.max(EMBED_MIN_SIZE, Math.round(parsed)));
};

const escapeAttribute = (value: string) =>
  value
    .replace(/&/g, "&amp;")
    .replace(/"/g, "&quot;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

/** `<iframe>` snippet embedding the respond page in "embed" mode (no top bar / footer). */
export const buildEmbedSnippet = ({
  url,
  title,
  width,
  height,
}: {
  url: string;
  title: string;
  width: number;
  height: number;
}): string =>
  [
    `<iframe src="${escapeAttribute(`${url}?embed=1`)}"`,
    `  width="${width}" height="${height}" frameborder="0"`,
    `  title="${escapeAttribute(title)}"></iframe>`,
  ].join("\n");

export const QR_PNG_SIZE = 1024;

/** Download filename of the QR code: `<slugified title or "form">-qr.<ext>`. */
export const qrFilename = (title: string, extension: "png" | "svg"): string => {
  const slug = title
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60)
    .replace(/-+$/g, "");
  return `${slug || "form"}-qr.${extension}`;
};
