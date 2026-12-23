"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { highlightsQuery } from "@/api/queries";
import type { Passage, Statement } from "@/api/types";
import type { Mark, ReaderTarget } from "@/features/reader/marks";
import { changeAddress } from "@/lib/address";
import { preparedContracts } from "@/lib/contracts";

import { evidenceOf, marksIn } from "./evidence";

/** Which place in which contract the reader shows, given what is selected in the answer. */
export function useSource(
  shown: { statements: Statement[]; passages: Passage[]; searched: string[] },
  selected: string | null,
) {
  // Counts up, so that choosing the same quote again scrolls back to it.
  const [visit, setVisit] = useState(0);
  const [isSheetOpen, setSheetOpen] = useState(false);

  const evidence = useMemo(() => evidenceOf(shown.statements), [shown.statements]);
  const passageIndex = selected?.startsWith("p") ? Number(selected.slice(1)) - 1 : -1;
  const passage = shown.passages[passageIndex];
  const quote =
    evidence.find(({ id }) => id === selected) ?? (passage ? undefined : evidence.at(0));
  const activeId = passage ? selected : (quote?.id ?? null);

  // Quotes carry their boxes. A passage is longer, so its boxes are fetched when needed.
  const passageBoxes = useQuery({
    ...highlightsQuery(passage?.document_id ?? "", passage?.start ?? 0, passage?.end ?? 0),
    enabled: passage !== undefined,
  });

  const place = passage ?? quote?.citation;
  const contractId = place?.document_id ?? (shown.searched.length === 1 ? shown.searched[0] : null);

  const marks = useMemo((): Mark[] => {
    if (!contractId) return [];
    const quotes = marksIn(contractId, evidence);
    if (!passage) return quotes;
    const highlights = passageBoxes.data ?? [];
    const mark = { id: `p${passageIndex + 1}`, label: "§", description: "Passage", highlights };
    return [...quotes, mark];
  }, [contractId, evidence, passage, passageIndex, passageBoxes.data]);

  const target: ReaderTarget | null = contractId
    ? {
        contractId,
        title: place?.document_title ?? titleOf(contractId),
        clause: place?.clause ?? null,
        page: place?.page ?? 1,
        key: `${contractId} ${activeId} ${visit}`,
      }
    : null;

  return {
    target,
    marks,
    activeId,
    active: quote
      ? { number: quote.statement, text: shown.statements[quote.statement - 1]?.text }
      : null,
    isSheetOpen,
    closeSheet: () => setSheetOpen(false),
    select: (id: string) => {
      changeAddress({ c: id }, "replace");
      setVisit((count) => count + 1);
      setSheetOpen(true);
    },
  };
}

const titleOf = (id: string) =>
  preparedContracts.find((contract) => contract.id === id)?.title ?? "Contract";
