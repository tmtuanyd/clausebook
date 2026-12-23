import type { Citation, Statement } from "@/api/types";
import type { Mark } from "@/features/reader/marks";

/** A quote of a statement, with the id that links it to its mark in the document. */
export interface Evidence {
  /** "2.1" is the first quote of the second statement. Also used in the page's address. */
  id: string;
  statement: number;
  citation: Citation;
}

export function evidenceOf(statements: Statement[]): Evidence[] {
  return statements.flatMap((statement, index) =>
    statement.citations.map((citation, position) => ({
      id: `${index + 1}.${position + 1}`,
      statement: index + 1,
      citation,
    })),
  );
}

/** What the open contract proves: every quote from it, not only the selected one. */
export function marksIn(contractId: string, evidence: Evidence[]): Mark[] {
  return evidence
    .filter(({ citation }) => citation.document_id === contractId)
    .map(({ id, statement, citation }) => ({
      id,
      label: String(statement),
      description: `Statement ${statement}: ${citation.quote}`,
      highlights: citation.highlights,
    }));
}

/** The contract all statements rest on, or null if there are several. */
export function onlyContract(evidence: Evidence[]): string | null {
  const titles = new Set(evidence.map(({ citation }) => citation.document_title));
  const [title] = titles;
  return titles.size === 1 && title ? title : null;
}
