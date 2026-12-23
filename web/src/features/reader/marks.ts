import type { PageHighlight } from "@/api/types";

/** A place in the open document that something in the interface refers to. */
export interface Mark {
  id: string;
  /** What the tag in the margin shows, such as the number of the statement. */
  label: string;
  /** For screen readers. */
  description: string;
  highlights: PageHighlight[];
}

/** What the reader shows: a contract, and the place in it to bring into view. */
export interface ReaderTarget {
  contractId: string;
  title: string;
  clause: string | null;
  page: number;
  /** Changes whenever the reader should move, even to the same place. */
  key: string;
}

export interface TagPosition {
  mark: Mark;
  /** Top of the first highlighted line, as a fraction of the page. */
  y: number;
  /** Where the tag is drawn, after moving it out of the way of the one above. */
  top: number;
}

/**
 * Lay out the tags in the margin of one page. Statements often cite neighbouring
 * lines, so tags are pushed down until none of them overlap.
 */
export function placeTags(marks: Mark[], page: number, pageHeight: number, gap: number) {
  const tags = marks
    .flatMap((mark): TagPosition[] => {
      const rects = mark.highlights.find((highlight) => highlight.page === page)?.rects;
      if (!rects?.length) return [];
      const y = Math.min(...rects.map((rect) => rect.y));
      return [{ mark, y, top: y * pageHeight }];
    })
    .sort((a, b) => a.y - b.y);
  let free = 0;
  for (const tag of tags) {
    tag.top = Math.max(tag.top, free);
    free = tag.top + gap;
  }
  return tags;
}

/** The page on which a mark starts, and how far down that page. */
export function startOf(highlights: PageHighlight[]): { page: number; y: number } | null {
  const first = highlights.find((highlight) => highlight.rects.length > 0);
  if (!first) return null;
  return { page: first.page, y: Math.min(...first.rects.map((rect) => rect.y)) };
}
