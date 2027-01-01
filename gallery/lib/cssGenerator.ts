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
const LENGTH_RE = /^-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|ch|vw|vh)?$/;
const COLOR_TOKEN_RE = /^#(?:[0-9a-fA-F]{3,8})$|^rgba?\([^)]*\)$/;
const CSS_NAMED_COLORS = new Set([
  "black", "silver", "gray", "grey", "white", "maroon", "red", "purple",
  "fuchsia", "magenta", "green", "lime", "olive", "yellow", "navy", "blue",
  "teal", "aqua", "cyan", "orange", "gold", "pink", "indigo", "violet",
  "coral", "crimson", "tomato", "salmon", "turquoise", "transparent",
  "currentcolor", "rebeccapurple",
]);

function isColorToken(token: string): boolean {
  return COLOR_TOKEN_RE.test(token) || CSS_NAMED_COLORS.has(token.toLowerCase());
}

const FILTER_FUNCTION_RE = /(blur|brightness|contrast|drop-shadow|grayscale|hue-rotate|invert|opacity|saturate|sepia)\(([^()]*)\)/g;
const FILTER_ARG_RE = /^-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|deg|rad|turn)?$/;

function isFilterCss(text: string): boolean {
  let sawFunction = false;
  const remainder = text.replace(
    FILTER_FUNCTION_RE,
    (full, name: string, args: string) => {
      const arg = args.trim();
      if (!arg) return full;
      if (name === "drop-shadow") {
        const tokens = arg.split(/\s+/);
        const lengths = tokens.filter((token) => LENGTH_RE.test(token));
        const colors = tokens.filter((token) => !LENGTH_RE.test(token));
        if (lengths.length < 2 || lengths.length > 3 || colors.length > 1) {
          return full;
        }
        if (colors.length === 1 && !isColorToken(colors[0])) return full;
      } else if (!FILTER_ARG_RE.test(arg)) {
        return full;
      }
      sawFunction = true;
      return " ";
    },
  );
  return sawFunction && remainder.trim() === "";
}

const FONT_FAMILY_TOKEN_RE = /^(?:'[^']*'|"[^"]*"|[A-Za-z_][A-Za-z0-9_-]*)$/;
const PROSE_CONNECTOR_RE = /\b(?:or|for|and|with|if|unless|when|plus)\b/i;

function isFontFamilyCss(text: string): boolean {
  return text.split(",").every((family) => {
    const trimmed = family.trim();
    if (!trimmed || PROSE_CONNECTOR_RE.test(trimmed)) return false;
    // A quoted font name is a single token even when it contains spaces.
    if (/^(?:'[^']*'|"[^"]*")$/.test(trimmed)) return true;
    const tokens = trimmed.split(/\s+/);
    return tokens.length >= 1 && tokens.length <= 5
      && tokens.every((token) => FONT_FAMILY_TOKEN_RE.test(token));
  });
}

const FONT_WEIGHT_RE = /^(?:[1-9]00|normal|bold|lighter|bolder)$/;
const TRANSITION_SEGMENT = String.raw`\d+(?:\.\d+)?(?:ms|s)(?:\s+(?:ease|ease-in|ease-out|ease-in-out|linear|step-start|step-end|steps\([^)]*\)|cubic-bezier\([^)]*\)|\d+(?:\.\d+)?(?:ms|s)))*`;
const TRANSITION_RE = new RegExp(
  `^(?:none|${TRANSITION_SEGMENT}(?:\\s*,\\s*${TRANSITION_SEGMENT})*)$`
);
const LETTER_SPACING_RE = /^(?:normal|0|-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|ch))$/;

function isTextShadowCss(text: string): boolean {
  if (text === "none") return true;
  return text.split(",").every((layer) => {
    const tokens = layer.trim().split(/\s+/);
    if (tokens.length < 2 || tokens.length > 4) return false;
    const lengths = tokens.filter((token) => LENGTH_RE.test(token));
    const colors = tokens.filter((token) => !LENGTH_RE.test(token));
    return lengths.length >= 2 && lengths.length <= 3
      && colors.length <= 1
      && (colors.length === 0 || isColorToken(colors[0]));
  });
}

function toCssValue(
  text: string,
  shape: RegExp | ((value: string) => boolean)
): string | undefined {
  const value = text
    .split(" or ")[0]
    .replace(/ \([^)]*\)$/, "")
    .replace(/([\d.]+)-([\d.]+)(?=px|rem|em|%|ms|s\b)/g, (_, min, max) =>
      String((Number(min) + Number(max)) / 2)
    );
  const matches = typeof shape === "function" ? shape(value) : shape.test(value);
  return matches ? value : undefined;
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
    const value = toCssValue(props.backdropFilter, isFilterCss);
    if (value) {
      baseStyle.backdropFilter = value;
      baseStyle.WebkitBackdropFilter = value;
    }
  }

  // Apply font-family
  if (props.fontFamily) {
    baseStyle.fontFamily = toCssValue(props.fontFamily, isFontFamilyCss);
  }

  // Apply font-weight
  if (props.fontWeight) {
    baseStyle.fontWeight = toCssValue(props.fontWeight, FONT_WEIGHT_RE);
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
    baseStyle.transition = toCssValue(props.transition, TRANSITION_RE);
  }

  // Apply filter
  if (props.filter) {
    baseStyle.filter = toCssValue(props.filter, isFilterCss);
  }

  // Apply text-shadow
  if (props.textShadow) {
    baseStyle.textShadow = toCssValue(props.textShadow, isTextShadowCss);
  }

  // Apply letter-spacing
  if (props.letterSpacing) {
    baseStyle.letterSpacing = toCssValue(props.letterSpacing, LETTER_SPACING_RE);
  }

  return baseStyle;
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
      ? `linear-gradient(135deg, ${c}33, ${c}11)`
      : `linear-gradient(135deg, ${c}22, ${c}11)`;
  }
  const c1 = colors[0];
  const c2 = colors[1];
  return isDark
    ? `linear-gradient(135deg, ${c1}44, ${c2}22)`
    : `linear-gradient(135deg, ${c1}22, ${c2}11)`;
}
