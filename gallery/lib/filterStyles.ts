import { StyleData } from "./types";

export interface Filters {
  search: string;
  status: string;
  type: string;
  complexity: string;
  era: string;
}

export const DEFAULT_FILTERS: Filters = {
  search: "",
  status: "active",
  type: "",
  complexity: "",
  era: "",
};

export function withStatusFilter(
  styles: StyleData[],
  filters: Filters,
  status: string
): Filters {
  const available = styles.filter((style) => !status || style.status === status);
  return {
    ...filters,
    status,
    type: available.some((s) => s.type === filters.type) ? filters.type : "",
    complexity: available.some((s) => s.complexity === filters.complexity) ? filters.complexity : "",
    era: available.some((s) => s.eraOrigin === filters.era) ? filters.era : "",
  };
}

export function getUniqueValues(
  styles: StyleData[],
  key: keyof StyleData
): string[] {
  const set = new Set<string>();
  for (const s of styles) {
    const val = String(s[key]).trim();
    if (val) set.add(val);
  }
  return Array.from(set).sort();
}

export function filterStyles(
  styles: StyleData[],
  filters: Filters
): StyleData[] {
  const words = filters.search.toLowerCase().split(/\s+/).filter(Boolean);

  return styles.filter((s) => {
    if (filters.status && s.status !== filters.status) return false;
    if (filters.type && s.type !== filters.type) return false;
    if (filters.complexity && s.complexity !== filters.complexity) return false;
    if (filters.era && s.eraOrigin !== filters.era) return false;

    if (words.length) {
      const searchable = [
        s.styleId,
        s.styleCategory,
        ...s.aliases,
        s.keywords,
        s.bestFor,
        s.eraOrigin,
        s.type,
        s.complexity,
      ]
        .join(" ")
        .toLowerCase();
      if (!words.every((word) => searchable.includes(word))) return false;
    }

    return true;
  });
}
