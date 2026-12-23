import type { Contract } from "@/api/types";
import contracts from "@/generated/data/contracts.json";

/** The prepared collection. Known at build time, so it is shown even if the API is down. */
export const preparedContracts: Contract[] = contracts;

const preparedIds = new Set(preparedContracts.map((contract) => contract.id));

/** Prepared contracts are static files; an upload is private and comes from the API. */
export function contractFileUrl(id: string): string {
  return preparedIds.has(id) ? `/contracts/${id}.pdf` : `/api/contracts/${id}/file`;
}

/** "10. Insurance / 10.05 / (c)" becomes "10. Insurance, 10.05 (c)". */
export function clauseLabel(clause: string): string {
  return clause.split(" / ").reduce((label, part) => {
    const isLetter = /^\(\w+\)$/.test(part);
    return `${label}${isLetter ? " " : ", "}${part}`;
  });
}
