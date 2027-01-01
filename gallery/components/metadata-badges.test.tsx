import assert from "node:assert/strict";
import test from "node:test";
import { renderToStaticMarkup } from "react-dom/server";

import type { StyleData } from "../lib/types";
import {
  getComplexityVariant,
  getLevelVariant,
  getTaxonomyValue,
  MetadataBadges,
} from "./MetadataBadges";
import { FilterBar } from "./FilterBar";
import { DEFAULT_FILTERS } from "../lib/filterStyles";

const baseStyle: StyleData = {
  no: 1,
  styleId: "minimalism",
  styleCategory: "Minimalism",
  aliases: [],
  status: "active",
  parentStyleId: "",
  replacementDomain: "",
  replacementId: "",
  preferredMode: "auto",
  type: "General",
  keywords: "",
  primaryColors: "",
  secondaryColors: "",
  effectsAnimation: "",
  bestFor: "",
  doNotUseFor: "",
  lightMode: "supported",
  darkMode: "conditional",
  performance: "cost:moderate|drivers:animation,blur",
  accessibility: "risk:high|requires:contrast-text-4.5,keyboard",
  mobileFriendly: "adaptable",
  conversionFocused: "",
  frameworkCompatibility: "tailwind",
  eraOrigin: "",
  complexity: "Medium",
  aiPromptKeywords: "",
  cssTechnicalKeywords: "",
  implementationChecklist: "",
  designSystemVariables: "",
  extractedColors: [],
  cssProperties: {},
};

test("extracts only the requested controlled taxonomy value", () => {
  assert.equal(getTaxonomyValue(baseStyle.performance, "cost"), "moderate");
  assert.equal(getTaxonomyValue(baseStyle.accessibility, "risk"), "high");
  assert.equal(getTaxonomyValue(baseStyle.performance, "risk"), "unknown");
});

test("trims padded taxonomy entries and matches keys case-insensitively", () => {
  assert.equal(getTaxonomyValue("cost:low | drivers:none", "cost"), "low");
  assert.equal(getTaxonomyValue("risk:high | requires:keyboard", "risk"), "high");
  assert.equal(getTaxonomyValue(" cost:moderate | drivers:blur ", "cost"), "moderate");
  assert.equal(getTaxonomyValue(" Cost : low | drivers:none ", "cost"), "low");
  assert.equal(getTaxonomyValue("cost:   | drivers:none", "cost"), "unknown");
  assert.equal(getTaxonomyValue("notcost:high | drivers:none", "cost"), "unknown");
  assert.equal(getTaxonomyValue("cost | drivers:none", "cost"), "unknown");
  assert.equal(getTaxonomyValue("cost:low", "   "), "unknown");
});

test("maps complexity values to semantic variants and unknown to gray", () => {
  assert.equal(getComplexityVariant("Low"), "green");
  assert.equal(getComplexityVariant("Medium"), "yellow");
  assert.equal(getComplexityVariant("High"), "red");
  assert.equal(getComplexityVariant(" high "), "red");
  assert.equal(getComplexityVariant("Unknown"), "gray");
  assert.equal(getComplexityVariant(""), "gray");
  assert.equal(getComplexityVariant("Custom"), "gray");
});

test("maps cost, risk, and mode support levels to semantic variants", () => {
  assert.equal(getLevelVariant("low"), "green");
  assert.equal(getLevelVariant("supported"), "green");
  assert.equal(getLevelVariant("moderate"), "yellow");
  assert.equal(getLevelVariant("conditional"), "yellow");
  assert.equal(getLevelVariant("high"), "red");
  assert.equal(getLevelVariant("not-recommended"), "red");
  assert.equal(getLevelVariant("unknown"), "gray");
});

test("renders concise labels with explicit accessible meaning", () => {
  const markup = renderToStaticMarkup(<MetadataBadges style={baseStyle} />);

  assert.match(markup, /aria-label="Style metadata"/);
  assert.match(markup, /class="sr-only">Performance cost: Moderate<\/span>/);
  assert.match(markup, /class="sr-only">Accessibility risk: High<\/span>/);
  assert.match(markup, /class="sr-only">Light mode support: Supported<\/span>/);
  assert.match(markup, /class="sr-only">Dark mode support: Conditional<\/span>/);
  assert.match(markup, /aria-hidden="true">A11y risk: High<\/span>/);
  assert.doesNotMatch(markup, /<span aria-label=/);
  assert.doesNotMatch(markup, /drivers:|requires:|WCAG|Excellent|Full/);
});

test("renders semantic badge colors for spaced taxonomy values and unknown complexity", () => {
  const markup = renderToStaticMarkup(
    <MetadataBadges
      style={{
        ...baseStyle,
        complexity: "Unknown",
        performance: "cost:low | drivers:none",
        accessibility: " risk : high | requires:keyboard ",
      }}
    />,
  );

  assert.match(markup, /bg-gray-100[^>]*><span class="sr-only">Complexity: Unknown<\/span>/);
  assert.match(markup, /bg-green-100[^>]*><span class="sr-only">Performance cost: Low<\/span>/);
  assert.match(markup, /bg-red-100[^>]*><span class="sr-only">Accessibility risk: High<\/span>/);
});

test("filter controls expose names and selected state", () => {
  const markup = renderToStaticMarkup(
    <FilterBar
      complexities={["Low"]}
      eras={["Modern"]}
      filters={{ ...DEFAULT_FILTERS, era: "Modern" }}
      onChange={() => undefined}
      onStatusChange={() => undefined}
      resultCount={50}
      totalCount={50}
      types={["General"]}
    />,
  );

  assert.match(markup, /aria-label="Status filter"[^>]*role="group"/);
  assert.match(markup, /aria-pressed="true"[^>]*>active<\/button>/);
  assert.match(markup, /aria-label="Type filter"[^>]*role="group"/);
  assert.match(markup, /aria-pressed="true"[^>]*>All<\/button>/);
  assert.match(markup, /<label[^>]*><span[^>]*>Era<\/span><select[^>]*>/);
  assert.match(markup, /<option value="">All eras<\/option>/);
  assert.match(markup, /<option value="Modern" selected="">Modern<\/option>/);
});
