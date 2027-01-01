import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";

import { hasTextSelectionIn, isNestedControlClick } from "../lib/nestedControl";
import { previewColors } from "../lib/previewColors";
import { InteractiveChecklist } from "./InteractiveChecklist";
import { StyleCardTitle } from "./StyleCardTitle";
import { StyleStatusBadge } from "./StyleStatusBadge";
import { UIControlsShowcase } from "./UIControlsShowcase";

// Stands in for a DOM element: closest() returns a marker node when the
// element itself, or one of the ancestors listed in `path`, matches one of the
// selector's parts (a tag name such as "button" or an attribute selector such
// as '[role="switch"]').
const controlNode = {};
function targetInside(...path: string[]) {
  return {
    closest: (selector: string) => {
      const parts = selector.split(",").map((part) => part.trim());
      return path.some((node) => parts.includes(node)) ? controlNode : null;
    },
  } as unknown as EventTarget;
}

// A card that contains only the nodes it is given.
function cardContaining(...nodes: unknown[]) {
  return { contains: (node: unknown) => nodes.includes(node) } as Pick<Node, "contains">;
}
const card = cardContaining(controlNode);

test("style card title is a keyboard-reachable button that opens the detail dialog", () => {
  const markup = renderToStaticMarkup(
    <StyleCardTitle name="Minimalism" onOpen={() => undefined} />,
  );
  const button = markup.match(/^<h3[^>]*>(<button[^>]*>)Minimalism<\/button><\/h3>$/);

  assert.ok(button, `title is not a button inside the heading: ${markup}`);
  assert.match(button[1], /\stype="button"/);
  assert.match(button[1], /\saria-haspopup="dialog"/);
});

test("style card title is plain text when nothing can be opened", () => {
  const markup = renderToStaticMarkup(<StyleCardTitle name="Minimalism" />);

  assert.match(markup, /^<h3[^>]*>Minimalism<\/h3>$/);
});

test("plain checklists give each semicolon-separated step its own checkbox", () => {
  // Fluent 2 and other platform styles use this format in data/styles.csv.
  const steps = [
    "Use official tokens and components",
    "preserve platform conventions",
    "test keyboard, contrast, zoom, motion preferences, and responsive behavior",
  ];
  const markup = renderToStaticMarkup(<InteractiveChecklist checklist={steps.join("; ")} />);

  assert.equal(markup.match(/type="checkbox"/g)?.length, 3);
  assert.match(markup, /0 of 3 completed/);
  for (const step of steps) assert.ok(markup.includes(`>${step}</span>`));
});

test("marked checklists preserve punctuation within each step", () => {
  const markup = renderToStaticMarkup(
    <InteractiveChecklist checklist="☐ Test keyboard, touch; include zoom, ☐ Verify contrast" />,
  );

  assert.equal(markup.match(/type="checkbox"/g)?.length, 2);
  assert.match(markup, />Test keyboard, touch; include zoom<\/span>/);
  assert.match(markup, />Verify contrast<\/span>/);
});

test("clicks on the card's own controls do not open the detail dialog", () => {
  assert.equal(isNestedControlClick(targetInside("button"), card), true);
  assert.equal(isNestedControlClick(targetInside("svg", "button"), card), true);
  assert.equal(isNestedControlClick(targetInside("input"), card), true);
  assert.equal(isNestedControlClick(targetInside("span", "label"), card), true);
  assert.equal(isNestedControlClick(targetInside("summary"), card), true);
  assert.equal(isNestedControlClick(targetInside('[role="switch"]'), card), true);

  assert.equal(isNestedControlClick(targetInside("div"), card), false);
  assert.equal(isNestedControlClick(targetInside("pre", "div"), card), false);
  assert.equal(isNestedControlClick(null, card), false);
  assert.equal(isNestedControlClick({} as EventTarget, card), false);
});

test("a control wrapped around the whole card does not block opening it", () => {
  assert.equal(isNestedControlClick(targetInside("div", "a"), cardContaining()), false);
});

test("a click that ends a text selection does not open the detail dialog", () => {
  const inside = {} as Node;
  const elsewhere = {} as Node;
  const card = cardContaining(inside);

  assert.equal(hasTextSelectionIn({ isCollapsed: false, anchorNode: inside }, card), true);
  assert.equal(hasTextSelectionIn({ isCollapsed: true, anchorNode: inside }, card), false);
  assert.equal(hasTextSelectionIn({ isCollapsed: false, anchorNode: elsewhere }, card), false);
  assert.equal(hasTextSelectionIn(null, card), false);
});

test("a selection dragged into or out of the card also stays untouched", () => {
  const inside = {} as Node;
  const elsewhere = {} as Node;
  const card = cardContaining(inside);

  assert.equal(
    hasTextSelectionIn({ isCollapsed: false, anchorNode: elsewhere, focusNode: inside }, card),
    true,
  );
  assert.equal(
    hasTextSelectionIn({ isCollapsed: false, anchorNode: inside, focusNode: elsewhere }, card),
    true,
  );
  assert.equal(
    hasTextSelectionIn({ isCollapsed: true, anchorNode: elsewhere, focusNode: inside }, card),
    false,
  );
  assert.equal(
    hasTextSelectionIn({ isCollapsed: false, anchorNode: elsewhere, focusNode: elsewhere }, card),
    false,
  );
});

function showcase(accentColor: string, secondaryColor: string, isDark = false) {
  return renderToStaticMarkup(
    <UIControlsShowcase
      accentColor={accentColor}
      secondaryColor={secondaryColor}
      borderRadius="8px"
      boxShadow="none"
      isDark={isDark}
    />,
  );
}

function textColor(markup: string, text: string) {
  return markup.match(new RegExp(`[;"]color:([^;"]+)[^>]*>${text}<`))?.[1];
}

test("preview labels stay readable on light and neon fills", () => {
  // Neubrutalism and Neumorphism in data/styles.csv.
  for (const [accent, secondary] of [["#FFEB3B", "#FF5252"], ["#C8E0F4", "#F5E0E8"]]) {
    const markup = showcase(accent, secondary);

    assert.equal(textColor(markup, "Primary"), "#000000");
    assert.equal(textColor(markup, "Secondary"), "#000000");
    assert.match(markup, /stroke="#000000"/);
    for (const text of ["Outline", "Design", "65", "Home"]) {
      assert.equal(textColor(markup, text), "#1e293b", text);
    }
    // The same accent is readable as text on the dark screen.
    assert.equal(textColor(showcase(accent, secondary, true), "Outline"), accent);
  }
});

test("preview labels keep white on dark fills and a readable accent as text", () => {
  const markup = showcase("#6750A4", "#7D5260");

  assert.match(textColor(markup, "Primary") ?? "", /^#fff/);
  assert.match(textColor(markup, "Secondary") ?? "", /^#fff/);
  assert.match(markup, /stroke="#fff/);
  assert.equal(textColor(markup, "Outline"), "#6750A4");
});

test("preview controls skip palette colors that match the screen", () => {
  const pick = (palette: string[], isDark = false) =>
    Object.values(previewColors(palette, isDark));

  // Minimalism, E-Ink and Bento Box Grid list the page background as a color.
  assert.deepEqual(pick(["#000000", "#FFFFFF", "#F5F1E8", "#808080"]), ["#000000", "#808080"]);
  assert.deepEqual(pick(["#FDFBF7", "#F5F5F5", "#1A1A1A", "#4A4A4A"]), ["#1A1A1A", "#4A4A4A"]);
  assert.deepEqual(pick(["#FFFFFF", "#F5F5F5"]), pick([]));
  // 3D & Hyperrealism starts with a navy that only the dark screen hides.
  assert.deepEqual(pick(["#001F3F", "#228B22", "#800020"], true), ["#228B22", "#800020"]);
});

test("preview controls keep the first two palette colors that can be seen", () => {
  for (const palette of [["#FFEB3B", "#FF5252", "#2196F3"], ["#C8E0F4", "#F5E0E8", "#E8E8E8"]]) {
    for (const isDark of [false, true]) {
      assert.deepEqual(Object.values(previewColors(palette, isDark)), palette.slice(0, 2));
    }
  }
  assert.deepEqual(previewColors(["#FFFFFF", "#F5F5F5"], true), {
    accentColor: "#FFFFFF",
    secondaryColor: "#F5F5F5",
  });
});

test("style status badge renders corresponding semantic colors for status types", () => {
  const activeMarkup = renderToStaticMarkup(<StyleStatusBadge status="active" />);
  assert.match(activeMarkup, /bg-green-100/);
  assert.match(activeMarkup, />active<\/span>/);

  const supplementalMarkup = renderToStaticMarkup(<StyleStatusBadge status="supplemental" />);
  assert.match(supplementalMarkup, /bg-blue-100/);
  assert.match(supplementalMarkup, />supplemental<\/span>/);

  const deprecatedMarkup = renderToStaticMarkup(<StyleStatusBadge status="deprecated" />);
  assert.match(deprecatedMarkup, /bg-red-100/);
  assert.match(deprecatedMarkup, />deprecated<\/span>/);

  const emptyMarkup = renderToStaticMarkup(<StyleStatusBadge status="" />);
  assert.equal(emptyMarkup, "");
});
