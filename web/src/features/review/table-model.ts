import type { Contract, Decision, ReviewCell, ReviewTable } from "@/api/types";

/** One question about one contract: what the model read, and what a person decided. */
export interface Finding {
  key: string;
  contract: Contract;
  columnKey: string;
  cell: ReviewCell;
  decision: Decision | null;
}

export const findingKey = (contractId: string, columnKey: string) => `${contractId}.${columnKey}`;

export function indexFindings(table: ReviewTable): Map<string, Finding> {
  const contracts = new Map(table.contracts.map((contract) => [contract.id, contract]));
  const decisions = new Map(
    table.decisions.map((item) => [findingKey(item.document_id, item.column_key), item]),
  );
  return new Map(
    table.cells.flatMap((cell): [string, Finding][] => {
      const key = findingKey(cell.document_id, cell.column_key);
      const contract = contracts.get(cell.document_id);
      if (!contract) return [];
      const decision = decisions.get(key) ?? null;
      return [[key, { key, contract, columnKey: cell.column_key, cell, decision }]];
    }),
  );
}

/** What the table holds now: a person's correction comes before the model's reading. */
export function valueOf({ cell, decision }: Finding): string {
  if (decision?.status === "corrected") return decision.value ?? "";
  if (cell.state === "found") return cell.value ?? "";
  return cell.state === "not_found" ? "Not found" : "Not confirmed";
}

/** The next finding without a decision, in reading order, starting over at the end. */
export function nextUndecided(table: ReviewTable, findings: Map<string, Finding>, after: string) {
  const order = table.contracts.flatMap((contract) =>
    table.columns.map((column) => findingKey(contract.id, column.key)),
  );
  const start = order.indexOf(after) + 1;
  return [...order.slice(start), ...order.slice(0, start)].find((key) => {
    const finding = findings.get(key);
    return finding && !finding.decision && key !== after;
  });
}

/** The table with one decision set or, if null, removed. */
export function withDecision(
  table: ReviewTable,
  place: Pick<Decision, "document_id" | "column_key">,
  decision: Decision | null,
): ReviewTable {
  const others = table.decisions.filter(
    (item) => item.document_id !== place.document_id || item.column_key !== place.column_key,
  );
  return { ...table, decisions: decision ? [...others, decision] : others };
}
