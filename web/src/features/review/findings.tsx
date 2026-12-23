"use client";

import type { FocusEvent } from "react";

import type { Contract, ReviewTable } from "@/api/types";
import { Button } from "@/components/button";
import { CheckIcon } from "@/components/icons";
import { plural } from "@/lib/format";
import { keepInView } from "@/lib/keep-in-view";

import { type Finding, findingKey, valueOf } from "./table-model";

interface FindingsProps {
  table: ReviewTable;
  findings: Map<string, Finding>;
  activeKey: string | null;
  onSelect: (key: string) => void;
  /** For uploads, which nobody has read yet. */
  onRead: (contractId: string) => void;
  reading: string | null;
}

/**
 * Browsers do not scroll to a focused cell that is partly under the fixed row or column.
 * Not for the mouse: moving the cell between press and release would lose the click.
 */
const showWhenTabbed = (event: FocusEvent<HTMLElement>) => {
  if (event.currentTarget.matches(":focus-visible")) keepInView(event.currentTarget);
};

/** One row per contract and one column per question. For wide screens. */
export function FindingsTable({ table, findings, activeKey, onSelect, ...read }: FindingsProps) {
  return (
    <table className="border-separate border-spacing-0 text-left text-sm">
      <thead>
        <tr>
          <th
            scope="col"
            className="sticky top-0 left-0 z-20 w-52 min-w-52 border-r border-b border-rule bg-raised px-5 py-2.5 font-semibold"
          >
            Contract
          </th>
          {table.columns.map((column) => (
            <th
              key={column.key}
              scope="col"
              title={column.question}
              className="sticky top-0 z-10 w-52 min-w-52 border-r border-b border-rule bg-raised px-4 py-2.5 font-semibold"
            >
              {column.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {table.contracts.map((contract) => (
          <tr key={contract.id}>
            <th
              scope="row"
              className="sticky left-0 z-10 border-r border-b border-rule bg-paper px-5 py-3 align-top font-semibold"
            >
              {contract.title}
              <span className="mt-0.5 block text-xs font-normal text-ink-soft">
                {plural(contract.page_count, "page")}
              </span>
            </th>
            {hasFindings(contract, table) ? (
              table.columns.map((column) => {
                const finding = findings.get(findingKey(contract.id, column.key));
                return (
                  <td key={column.key} className="h-px border-r border-b border-rule p-0">
                    {finding && (
                      <button
                        type="button"
                        ref={finding.key === activeKey ? keepInView : undefined}
                        aria-pressed={finding.key === activeKey}
                        onClick={() => onSelect(finding.key)}
                        onFocus={showWhenTabbed}
                        // The margins keep the cell clear of the header row and the first column.
                        className={`flex size-full scroll-mt-11 scroll-ml-52 items-start gap-2 px-4 py-3 text-left transition-colors focus-visible:outline-offset-[-2px] ${
                          finding.key === activeKey
                            ? "bg-marker-soft shadow-[inset_0_0_0_2px_var(--marker-line)]"
                            : "hover:bg-raised"
                        }`}
                      >
                        <FindingValue finding={finding} />
                      </button>
                    )}
                  </td>
                );
              })
            ) : (
              <td colSpan={table.columns.length} className="border-b border-rule px-4 py-3">
                <Unread contract={contract} {...read} />
              </td>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The same findings, grouped by contract. For narrow screens. */
export function FindingsList({ table, findings, activeKey, onSelect, ...read }: FindingsProps) {
  return (
    <ul className="divide-y divide-rule border-y border-rule">
      {table.contracts.map((contract) => {
        const own = table.columns.flatMap((column) => {
          const finding = findings.get(findingKey(contract.id, column.key));
          return finding ? [{ column, finding }] : [];
        });
        const decided = own.filter(({ finding }) => finding.decision).length;
        return (
          <li key={contract.id}>
            <details open={activeKey?.startsWith(`${contract.id}.`) || undefined}>
              <summary className="px-5 py-3.5 text-sm font-semibold">
                {contract.title}
                <span className="block text-xs font-normal text-ink-soft tabular-nums">
                  {own.length > 0 ? `${decided} of ${own.length} checked` : "Not read yet"}
                </span>
              </summary>
              {own.length === 0 && (
                <div className="px-5 pb-4">
                  <Unread contract={contract} {...read} />
                </div>
              )}
              <ul className="pb-2">
                {own.map(({ column, finding }) => (
                  <li key={column.key}>
                    <button
                      type="button"
                      onClick={() => onSelect(finding.key)}
                      className="block w-full px-5 py-2.5 text-left text-sm active:bg-raised"
                    >
                      <span className="block text-xs text-ink-soft">{column.label}</span>
                      <span className="flex items-start gap-2">
                        <FindingValue finding={finding} />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </details>
          </li>
        );
      })}
    </ul>
  );
}

const hasFindings = (contract: Contract, table: ReviewTable) =>
  table.cells.some((cell) => cell.document_id === contract.id);

/** Blue is the pen: whatever a person has confirmed or written. */
function FindingValue({ finding }: { finding: Finding }) {
  const { cell, decision } = finding;
  const colour = decision
    ? "text-pen"
    : cell.state === "found"
      ? ""
      : cell.state === "not_found"
        ? "text-ink-soft"
        : "text-strike";
  return (
    <>
      <span className={`line-clamp-3 min-w-0 flex-1 font-serif ${colour}`}>{valueOf(finding)}</span>
      {decision && (
        <span className="mt-1 text-pen">
          <CheckIcon />
          <span className="sr-only">{decision.status}</span>
        </span>
      )}
    </>
  );
}

function Unread({
  contract,
  onRead,
  reading,
}: { contract: Contract } & Pick<FindingsProps, "onRead" | "reading">) {
  const isReading = reading === contract.id;
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <Button disabled={reading !== null} onClick={() => onRead(contract.id)}>
        {isReading ? "Reading the contract" : "Read into the table"}
      </Button>
      <p className="text-ink-soft">
        {isReading ? "This takes about half a minute." : "Uses one of today’s questions."}
      </p>
    </div>
  );
}
