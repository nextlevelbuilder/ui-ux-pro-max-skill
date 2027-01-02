// A smaller difference than this in every RGB channel reads as the same color.
const MIN_CHANNEL_DIFFERENCE = 30;

// Accept #RGB, #RRGGBB and #RRGGBBAA (alpha ignored for contrast); return null
// for anything else so invalid hex never turns into NaN channel comparisons.
function channels(hex: string): number[] | null {
  const match = /^#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$/.exec(
    String(hex).trim(),
  );
  if (!match) return null;
  let digits = match[1].slice(0, 6);
  if (digits.length === 3) {
    digits = digits
      .split("")
      .map((digit) => digit + digit)
      .join("");
  }
  return [0, 2, 4].map((i) => parseInt(digits.slice(i, i + 2), 16));
}

function normalizeHex(hex: string): string | null {
  const rgb = channels(hex);
  if (!rgb) return null;
  return (
    "#" +
    rgb.map((value) => value.toString(16).padStart(2, "0")).join("").toUpperCase()
  );
}

function luminance(hex: string): number {
  const rgb = channels(hex);
  if (!rgb) return 0;
  const [r, g, b] = rgb
    .map((v) => v / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast at or above the 4.5:1 minimum for normal text. */
export function isReadableOn(text: string, background: string): boolean {
  if (!channels(text) || !channels(background)) return false;
  const [a, b] = [luminance(text), luminance(background)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) >= 4.5;
}

/** Label color for a filled control: white where it is readable, else black. */
export function labelColorOn(fill: string): string {
  return isReadableOn("#ffffff", fill) ? "#ffffff" : "#000000";
}

/** Screen color behind the preview controls. */
export function previewBackground(isDark: boolean): string {
  return isDark ? "#1a1a2e" : "#ffffff";
}

/**
 * Accent and secondary color of a preview: the first two hex colors of the
 * palette that stand out from the screen. Many palettes start with the page
 * background, and controls in that color would be invisible.
 */
export function previewColors(
  palette: string[],
  isDark: boolean
): { accentColor: string; secondaryColor: string } {
  const screen = channels(previewBackground(isDark))!;
  const visible: string[] = [];
  for (const entry of palette) {
    const color = normalizeHex(entry);
    if (!color) continue;
    const rgb = channels(color)!;
    if (rgb.some((value, i) => Math.abs(value - screen[i]) >= MIN_CHANNEL_DIFFERENCE)) {
      visible.push(color);
    }
  }
  return {
    accentColor: visible[0] || (isDark ? "#6366f1" : "#3b82f6"),
    secondaryColor:
      visible[1] || visible[0] || (isDark ? "#8b5cf6" : "#6366f1"),
  };
}
