import React from "react";

const CSS_PROPERTY_MAP: Record<string, string> = {
  "border-radius": "borderRadius",
  "box-shadow": "boxShadow",
  "backdrop-filter": "backdropFilter",
  "-webkit-backdrop-filter": "WebkitBackdropFilter",
  background: "background",
  "background-color": "backgroundColor",
  color: "color",
  "font-family": "fontFamily",
  "font-weight": "fontWeight",
  "font-size": "fontSize",
  border: "border",
  transition: "transition",
  transform: "transform",
  filter: "filter",
  opacity: "opacity",
  "mix-blend-mode": "mixBlendMode",
  "text-shadow": "textShadow",
  "letter-spacing": "letterSpacing",
  gap: "gap",
  padding: "padding",
  "max-width": "maxWidth",
  display: "display",
  "text-transform": "textTransform",
};

export function parseCssKeywords(
  cssTechnical: string
): Record<string, string> {
  const result: Record<string, string> = {};
  if (!cssTechnical) return result;

  // Match patterns like "property: value". A comma or semicolon ends the value,
  // but not one inside parentheses (nested one deep), so rgba(0,0,0,0.1) and
  // linear-gradient(135deg, rgba(0,0,0,0.2), #fff) stay whole.
  const re = /([\w-]+)\s*:\s*((?:\((?:[^()]|\([^()]*\))*\)|[^,;])+?)(?=\s*[,;]|\s+[\w-]+\s*:|$)/g;
  let match;

  while ((match = re.exec(cssTechnical)) !== null) {
    const prop = match[1].trim().toLowerCase();
    const val = match[2].trim();
    if (CSS_PROPERTY_MAP[prop]) {
      result[CSS_PROPERTY_MAP[prop]] = val;
    }
  }

  return result;
}

// The CSS column is written for people: "12-16px", "0px (cards) or 9999px (buttons)",
// "natural soft". Keep the first option without its note, use the middle of a range,
// and drop prose, so that the preview falls back to its default instead of to nothing.
function toCssValue(text: string, shape: RegExp): string | undefined {
  const value = text
    .split(" or ")[0]
    .replace(/ \([^)]*\)$/, "")
    .replace(/([\d.]+)-([\d.]+)(?=px|rem|em|%)/g, (_, min, max) =>
      String((Number(min) + Number(max)) / 2)
    );
  return shape.test(value) ? value : undefined;
}

export function generatePreviewStyle(
  style: { extractedColors: string[]; cssProperties: Record<string, string> },
  isDark: boolean
): React.CSSProperties {
  const colors = style.extractedColors;
  const props = style.cssProperties;

  const baseStyle: React.CSSProperties = {};

  // Apply border-radius
  if (props.borderRadius) {
    baseStyle.borderRadius = toCssValue(props.borderRadius, /^\d\S*$/);
  }

  // Apply box-shadow
  if (props.boxShadow) {
    baseStyle.boxShadow = toCssValue(
      props.boxShadow,
      /^(none|(inset )?-?\d\S* -?\d.*)$/
    );
  }

  // Apply backdrop-filter
  if (props.backdropFilter) {
    baseStyle.backdropFilter = props.backdropFilter;
    baseStyle.WebkitBackdropFilter = props.backdropFilter;
  }

  // Apply font-family
  if (props.fontFamily) {
    baseStyle.fontFamily = props.fontFamily;
  }

  // Apply font-weight
  if (props.fontWeight) {
    baseStyle.fontWeight = props.fontWeight;
  }

  // Apply border, if it names a color: without one it is drawn in the text color
  if (props.border) {
    baseStyle.border = toCssValue(
      props.border,
      /^(none|\d\S* (solid|dashed|dotted|double) .+)$/
    );
  }

  // Apply transition
  if (props.transition) {
    baseStyle.transition = props.transition;
  }

  // Apply filter
  if (props.filter) {
    baseStyle.filter = props.filter;
  }

  // Apply text-shadow
  if (props.textShadow) {
    baseStyle.textShadow = props.textShadow;
  }

  // Apply letter-spacing
  if (props.letterSpacing) {
    baseStyle.letterSpacing = props.letterSpacing;
  }

  return baseStyle;
}

const HEX6_RE = /^#[0-9A-Fa-f]{6}$/;
const RGBA_RE = /^rgba\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*([\d.]+)\s*\)$/;
const RGB_RE = /^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/;

/**
 * Apply a two-digit hex opacity to a color.
 *
 * Hex colors accept the suffix directly; rgb()/rgba() colors need the alpha
 * channel expressed numerically instead, because appending "22" to
 * "rgba(30,41,59,0.2)" produces invalid CSS. Any other valid CSS color
 * (e.g. a 3-digit hex or hsl()) is returned unchanged.
 */
export function withAlpha(color: string, alphaHex: string): string {
  const value = color.trim();
  if (HEX6_RE.test(value)) {
    return `${value}${alphaHex}`;
  }
  const factor = Math.round((parseInt(alphaHex, 16) / 255) * 1000) / 1000;
  const rgba = RGBA_RE.exec(value);
  if (rgba) {
    const opacity = Math.round(Number(rgba[4]) * factor * 1000) / 1000;
    return `rgba(${rgba[1]}, ${rgba[2]}, ${rgba[3]}, ${opacity})`;
  }
  const rgb = RGB_RE.exec(value);
  if (rgb) {
    return `rgba(${rgb[1]}, ${rgb[2]}, ${rgb[3]}, ${factor})`;
  }
  return value;
}

export function generateBackgroundGradient(
  colors: string[],
  isDark: boolean
): string {
  if (colors.length === 0) {
    return isDark
      ? "linear-gradient(135deg, #1a1a2e, #16213e)"
      : "linear-gradient(135deg, #f5f7fa, #c3cfe2)";
  }
  if (colors.length === 1) {
    const c = colors[0];
    return isDark
      ? `linear-gradient(135deg, ${withAlpha(c, "33")}, ${withAlpha(c, "11")})`
      : `linear-gradient(135deg, ${withAlpha(c, "22")}, ${withAlpha(c, "11")})`;
  }
  const c1 = colors[0];
  const c2 = colors[1];
  return isDark
    ? `linear-gradient(135deg, ${withAlpha(c1, "44")}, ${withAlpha(c2, "22")})`
    : `linear-gradient(135deg, ${withAlpha(c1, "22")}, ${withAlpha(c2, "11")})`;
}
