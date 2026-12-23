import type { ReviewTable } from "@/api/types";

import { findingKey, indexFindings, valueOf } from "./table-model";

/** One row per finding, with its source, so that the file can be checked without the app. */
export function reviewCsv(table: ReviewTable): string {
  const findings = indexFindings(table);
  const rows = table.contracts.flatMap((contract) =>
    table.columns.flatMap((column) => {
      const finding = findings.get(findingKey(contract.id, column.key));
      if (!finding) return [];
      const { cell, decision } = finding;
      return [
        [
          contract.title,
          column.label,
          valueOf(finding),
          decision?.status ?? "not checked",
          cell.citations.map((citation) => citation.quote).join(" | "),
          cell.citations.map((citation) => `page ${citation.page}`).join(" | "),
        ],
      ];
    }),
  );
  return [["Contract", "Question", "Value", "Decision", "Quotes", "Pages"], ...rows]
    .map((row) => row.map(csvField).join(","))
    .join("\r\n");
}

/**
 * Contract text is untrusted, and a spreadsheet runs a field that begins with one of
 * these characters as a formula. A leading quote makes it plain text.
 */
export function csvField(value: string): string {
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return `"${safe.replaceAll('"', '""')}"`;
}
