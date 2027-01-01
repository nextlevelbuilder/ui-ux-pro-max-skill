import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import path from "node:path";
import test from "node:test";

import { generatePreviewStyle, parseCssKeywords } from "./cssGenerator";
import { DEFAULT_FILTERS, filterStyles, withStatusFilter } from "./filterStyles";
import { parseStylesCSV } from "./parseStyles";

const headers = [
  "Status", "Style Category", "No", "Style ID", "Aliases", "Parent Style ID",
  "Replacement Domain", "Replacement ID", "Preferred Mode", "Type", "Keywords", "Primary Colors",
  "Secondary Colors", "Effects & Animation", "Best For", "Do Not Use For",
  "Light Mode ✓", "Dark Mode ✓", "Performance", "Accessibility",
  "Mobile-Friendly", "Conversion-Focused", "Framework Compatibility", "Era/Origin",
  "Complexity", "AI Prompt Keywords", "CSS/Technical Keywords",
  "Implementation Checklist", "Design System Variables",
];

function row(status: string, id: string, replacement = "", era = ""): string {
  const values: Record<string, string> = {
    Status: status, "Style Category": id, No: status === "active" ? "1" : "2",
    "Style ID": id, Aliases: `${id}-alias`, "Replacement Domain": replacement,
    "Replacement ID": replacement ? "Hero + CTA" : "", Type: "General",
    Keywords: "clean", "Primary Colors": "#ffffff", "Secondary Colors": "#000000",
    "CSS/Technical Keywords": "display: grid", Complexity: "Low", "Era/Origin": era,
  };
  return headers.map((header) => JSON.stringify(values[header] || "")).join(",");
}

test("parses taxonomy fields by header name", () => {
  const styles = parseStylesCSV([
    headers.join(","),
    row("deprecated", "legacy-layout", "landing"),
  ].join("\n"));
  assert.equal(styles[0].styleId, "legacy-layout");
  assert.equal(styles[0].status, "deprecated");
  assert.equal(styles[0].replacementDomain, "landing");
  assert.equal(styles[0].replacementId, "Hero + CTA");
});

test("gallery defaults to active and exposes explicit status views", () => {
  const styles = parseStylesCSV([
    headers.join(","),
    row("active", "active-style"),
    row("supplemental", "candidate-style"),
    row("deprecated", "legacy-style", "landing"),
  ].join("\n"));
  assert.deepEqual(filterStyles(styles, DEFAULT_FILTERS).map((s) => s.styleId), [
    "active-style",
  ]);
  assert.deepEqual(
    filterStyles(styles, { ...DEFAULT_FILTERS, status: "supplemental" }).map(
      (style) => style.styleId
    ),
    ["candidate-style"],
  );
  assert.equal(filterStyles(styles, { ...DEFAULT_FILTERS, status: "" }).length, 3);
});

test("changing status clears an unavailable era and retains an available era", () => {
  const styles = parseStylesCSV([
    headers.join(","),
    row("active", "swiss-style", "", "1950s Swiss"),
    row("active", "modern-active", "", "2020s Modern"),
    row("supplemental", "modern-candidate", "", "2020s Modern"),
  ].join("\n"));
  const filters = { ...DEFAULT_FILTERS, era: "1950s Swiss", search: "clean" };

  const supplemental = withStatusFilter(styles, filters, "supplemental");
  assert.deepEqual(supplemental, { ...filters, status: "supplemental", era: "" });
  assert.deepEqual(filterStyles(styles, supplemental).map((style) => style.styleId), [
    "modern-candidate",
  ]);

  const modern = { ...filters, era: "2020s Modern" };
  assert.deepEqual(withStatusFilter(styles, modern, "supplemental"), {
    ...modern,
    status: "supplemental",
  });
  assert.deepEqual(withStatusFilter(styles, filters, ""), { ...filters, status: "" });
});

test("changing status clears only unavailable type and complexity filters", () => {
  const styles = parseStylesCSV([
    headers.join(","),
    row("active", "liquid-glass"),
    row("supplemental", "mobile-style"),
    row("deprecated", "legacy-layout", "landing"),
  ].join("\n"));
  styles[0].type = "Platform/Material";
  styles[0].complexity = "High";
  styles[1].complexity = "High";

  const filters = {
    ...DEFAULT_FILTERS, search: "clean", type: "Platform/Material", complexity: "High",
  };
  const supplemental = withStatusFilter(styles, filters, "supplemental");
  assert.deepEqual(supplemental, { ...filters, status: "supplemental", type: "" });
  assert.deepEqual(filterStyles(styles, supplemental).map((s) => s.styleId), ["mobile-style"]);

  const general = { ...supplemental, type: "General" };
  const deprecated = withStatusFilter(styles, general, "deprecated");
  assert.deepEqual(deprecated, { ...general, status: "deprecated", complexity: "" });
  assert.deepEqual(filterStyles(styles, deprecated).map((s) => s.styleId), ["legacy-layout"]);
  assert.deepEqual(withStatusFilter(styles, filters, ""), { ...filters, status: "" });
});

test("parser rejects missing or unknown status", () => {
  assert.throws(
    () => parseStylesCSV([headers.join(","), row("", "missing-status")].join("\n")),
    /Unknown or missing style status/,
  );
  assert.throws(
    () => parseStylesCSV([headers.join(","), row("draft", "draft-style")].join("\n")),
    /Unknown or missing style status/,
  );
});

test("parses quoted multiline fields as one record", () => {
  const multiline = row("active", "multiline-style").replace(
    '"clean"',
    '"clean\nlayered"',
  );
  const styles = parseStylesCSV([headers.join(","), multiline].join("\r\n"));
  assert.equal(styles.length, 1);
  assert.equal(styles[0].keywords, "clean\nlayered");
});

test("CSS values keep the commas inside parentheses", () => {
  // adapted from Bento Box Grid, Glassmorphism and Bold Typography in data/styles.csv
  assert.deepEqual(
    parseCssKeywords(
      "display: grid, grid-template-columns: repeat(4, 1fr), gap: 16px, border-radius: 24px, box-shadow: 0 4px 6px rgba(0,0,0,0.05)",
    ),
    { display: "grid", gap: "16px", borderRadius: "24px", boxShadow: "0 4px 6px rgba(0,0,0,0.05)" },
  );
  assert.deepEqual(
    parseCssKeywords(
      "background: rgba(255, 255, 255, 0.15), border: 1px solid rgba(255,255,255,0.2), -webkit-backdrop-filter: blur(15px), z-index layering for depth",
    ),
    {
      background: "rgba(255, 255, 255, 0.15)",
      border: "1px solid rgba(255,255,255,0.2)",
      WebkitBackdropFilter: "blur(15px)",
    },
  );
  assert.deepEqual(parseCssKeywords("transition: 200ms cubic-bezier(0.25,0,0,1)"), {
    transition: "200ms cubic-bezier(0.25,0,0,1)",
  });
  assert.deepEqual(
    parseCssKeywords("background: linear-gradient(135deg, rgba(0,0,0,0.2), #FFFFFF), opacity: 0.9"),
    { background: "linear-gradient(135deg, rgba(0,0,0,0.2), #FFFFFF)", opacity: "0.9" },
  );
});

test("an unclosed parenthesis does not swallow the CSS pairs after it", () => {
  assert.deepEqual(parseCssKeywords("border: 1px solid rgba(0,0,0, gap: 8px"), {
    border: "1px solid rgba(0",
    gap: "8px",
  });
});

function previewOf(css: string) {
  const { borderRadius, boxShadow, border } = generatePreviewStyle(
    { extractedColors: [], cssProperties: parseCssKeywords(css) },
    false,
  );
  return { borderRadius, boxShadow, border };
}

test("preview turns ranges, notes and alternatives into one CSS value", () => {
  // from Neumorphism, Organic Biophilic, Bauhaus and Pixel Art in data/styles.csv
  assert.equal(previewOf("border-radius: 12-16px").borderRadius, "14px");
  assert.equal(previewOf("border-radius: 16-24px (varied)").borderRadius, "20px");
  assert.equal(
    previewOf("border-radius: 0px (cards/inputs) or 9999px (buttons/FAB)").borderRadius,
    "0px",
  );
  assert.equal(previewOf("box-shadow: 4px 0 0 #000 (pixel border)").boxShadow, "4px 0 0 #000");
});

test("preview drops prose so that the default applies", () => {
  // from Y2K Aesthetic, Soft UI Evolution, Brutalism and others in data/styles.csv
  const none = { borderRadius: undefined, boxShadow: undefined, border: undefined };
  assert.deepEqual(
    previewOf("border-radius: 50% for bubbles, box-shadow: softer multi-layer (0 2px 4px), border: visible 2-4px"),
    none,
  );
  assert.deepEqual(
    previewOf("border-radius: organic (varied), box-shadow: inset for press, border: dashed/dotted patterns"),
    none,
  );
  // Claymorphism: a border without a color would be a near-black frame
  assert.equal(previewOf("border: 3-4px solid").border, undefined);
});

test("preview keeps values that are already valid CSS", () => {
  for (const css of [
    { borderRadius: "24px", boxShadow: "0 8px 32px rgba(0,0,0,0.1)", border: "1px solid rgba(255,255,255,0.2)" },
    { borderRadius: "0px", boxShadow: "inset -2px -2px 8px", border: "3px solid black" },
    { borderRadius: "50%", boxShadow: "none", border: "none" },
  ]) {
    assert.deepEqual(
      previewOf(`border-radius: ${css.borderRadius}, box-shadow: ${css.boxShadow}, border: ${css.border}`),
      css,
    );
  }
});

function fullPreviewOf(css: string) {
  return generatePreviewStyle(
    { extractedColors: [], cssProperties: parseCssKeywords(css) },
    false,
  );
}

function definedStyle(style: Record<string, unknown>) {
  return Object.fromEntries(
    Object.entries(style).filter(([, value]) => value !== undefined),
  );
}

test("preview drops prose and empty filter functions in forwarded properties", () => {
  // Values taken from Brutalism, Glassmorphism, Neon Glow and Y2K Aesthetic in data/styles.csv
  const style = fullPreviewOf(
    "font-family: serif for reading, font-weight: 700+, transition: hover states, " +
    "filter: drop-shadow(), backdrop-filter: blur(), text-shadow: neon glow, letter-spacing: wide",
  );
  assert.deepEqual(definedStyle(style), {});
  assert.deepEqual(
    definedStyle(fullPreviewOf(
      "font-family: Inter/Helvetica, font-weight: 400-700, transition: none or 0s, " +
      "filter: brightness(0.8) if needed, text-shadow: RGB offset (-2px 0 red, 2px 0 cyan)",
    )),
    { transition: "none" },
  );
  assert.equal(fullPreviewOf("filter: sepia() contrast() saturate(0.8)").filter, undefined);
  assert.equal(fullPreviewOf("filter: hue-rotate").filter, undefined);
});

test("preview keeps valid forwarded CSS values", () => {
  const style = fullPreviewOf(
    "font-family: 'Press Start 2P', font-weight: 700, " +
    "transition: 200ms cubic-bezier(0.25,0,0,1), filter: saturate(150%), " +
    "backdrop-filter: blur(40px) saturate(180%), text-shadow: 0 0 5px cyan, " +
    "letter-spacing: -0.05em",
  );
  assert.deepEqual(definedStyle(style), {
    fontFamily: "'Press Start 2P'",
    fontWeight: "700",
    transition: "200ms cubic-bezier(0.25,0,0,1)",
    filter: "saturate(150%)",
    backdropFilter: "blur(40px) saturate(180%)",
    WebkitBackdropFilter: "blur(40px) saturate(180%)",
    textShadow: "0 0 5px cyan",
    letterSpacing: "-0.05em",
  });
  assert.equal(fullPreviewOf("font-family: system-ui or monospace").fontFamily, "system-ui");
  assert.equal(fullPreviewOf("transition: 150-300ms ease-out").transition, "225ms ease-out");
});

test("every catalog style emits only valid CSS values in the preview", () => {
  const csv = readFileSync(path.resolve(__dirname, "../../data/styles.csv"), "utf8");
  for (const style of parseStylesCSV(csv)) {
    const preview = generatePreviewStyle(
      { extractedColors: style.extractedColors, cssProperties: style.cssProperties },
      false,
    );
    for (const [property, value] of Object.entries(preview)) {
      if (value === undefined) continue;
      assert.equal(typeof value, "string", `${style.styleId} ${property}`);
      assert.doesNotMatch(value as string, /\b(?:or|for|and|with|if)\b|\(\s*\)|\+/, `${style.styleId} ${property}: ${value}`);
    }
  }
});
