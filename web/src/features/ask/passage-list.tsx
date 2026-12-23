"use client";

import type { Passage } from "@/api/types";
import { clauseLabel } from "@/lib/contracts";

/** The clauses that the search returned, with the place each search method gave them. */
export function PassageList({
  passages,
  activeId,
  onSelect,
}: {
  passages: Passage[];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <ol className="divide-y divide-rule">
      {passages.map((passage, index) => {
        const id = `p${index + 1}`;
        const isActive = id === activeId;
        return (
          <li key={passage.chunk_id}>
            <button
              type="button"
              aria-pressed={isActive}
              onClick={() => onSelect(id)}
              className="group block w-full py-3 text-left"
            >
              <span className="block text-sm font-semibold group-hover:text-pen">
                <span
                  data-thread-start={isActive ? "" : undefined}
                  className={isActive ? "marked" : ""}
                >
                  {clauseLabel(passage.clause)}
                </span>
              </span>
              <span className="block text-xs text-ink-soft">
                {passage.document_title}, page {passage.page}
              </span>
              <span
                className={`mt-1 font-serif text-sm ${isActive ? "line-clamp-6" : "line-clamp-2 text-ink-soft"}`}
              >
                {passage.text}
              </span>
              <span className="mt-1 block text-xs text-ink-soft tabular-nums">
                {ranks(passage)}
              </span>
            </button>
          </li>
        );
      })}
    </ol>
  );
}

function ranks({ keyword_rank, vector_rank }: Passage): string {
  const words = keyword_rank ? `Match by words: number ${keyword_rank}` : "No match by words";
  const meaning = vector_rank ? `by meaning: number ${vector_rank}` : "none by meaning";
  return `${words}, ${meaning}`;
}
