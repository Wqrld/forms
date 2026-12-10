/** Spaces (also no-break and narrow ones) and apostrophes used as thousands separators. */
const GROUPING = /[\s  '’]/g;
const PLAIN = /^[+-]?(\d+\.?\d*|\.\d+)$/;
const THOUSANDS_COMMA = /^[+-]?\d{1,3}(,\d{3})+(\.\d+)?$/;

/**
 * Number typed by a respondent, or `null` if it is not one. The decimal separator is "." or ",":
 * when both are present the last one is the decimal separator ("1.234,5" and "1,234.5" are
 * 1234.5); a lone comma is a decimal separator, except for English locales, where "1,234" is
 * a thousand-grouped integer.
 */
export const parseNumber = (text: string, locale = "en"): number | null => {
  let value = text.replace(GROUPING, "").replace(/−/g, "-");
  if (value === "") {
    return null;
  }
  const lastComma = value.lastIndexOf(",");
  const lastDot = value.lastIndexOf(".");
  if (lastComma !== -1 && lastDot !== -1) {
    const decimal = lastComma > lastDot ? "," : ".";
    const group = decimal === "," ? "." : ",";
    value = value.split(group).join("");
    value = value.replace(decimal, ".");
  } else if (lastComma !== -1) {
    value =
      locale.startsWith("en") && THOUSANDS_COMMA.test(value)
        ? value.split(",").join("")
        : value.replace(",", ".");
  }
  if (!PLAIN.test(value)) {
    return null;
  }
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};
