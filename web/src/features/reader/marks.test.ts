import { expect, it } from "vitest";

import { type Mark, placeTags, startOf } from "./marks";

const mark = (id: string, page: number, y: number): Mark => ({
  id,
  label: id,
  description: id,
  highlights: [{ page, rects: [{ x: 0.1, y, width: 0.5, height: 0.01 }] }],
});

it("puts tags beside their lines and moves the ones that would overlap", () => {
  const tags = placeTags([mark("b", 1, 0.105), mark("a", 1, 0.1), mark("c", 1, 0.5)], 1, 1000, 24);
  expect(tags.map((tag) => [tag.mark.id, tag.top])).toEqual([
    ["a", 100],
    ["b", 124],
    ["c", 500],
  ]);
});

it("leaves out marks of other pages", () => {
  expect(placeTags([mark("a", 2, 0.1)], 1, 1000, 24)).toEqual([]);
});

it("finds where a mark starts, and copes with one that has no position", () => {
  expect(startOf(mark("a", 3, 0.2).highlights)).toEqual({ page: 3, y: 0.2 });
  expect(startOf([])).toBeNull();
});
