"use client";

import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";

import { capabilitiesQuery, reviewQuery } from "@/api/queries";
import type { ReviewTable } from "@/api/types";
import { Button } from "@/components/button";
import { Notice } from "@/components/notice";
import type { Mark, ReaderTarget } from "@/features/reader/marks";
import { Workspace } from "@/features/reader/workspace";
import { changeAddress } from "@/lib/address";

import { reviewCsv } from "./csv";
import { FindingPanel } from "./finding-panel";
import { FindingsList, FindingsTable } from "./findings";
import { type Finding, findingKey, indexFindings, nextUndecided } from "./table-model";
import { useDecide, useReadContract } from "./use-decisions";

const doNothing = () => undefined;

/** The recorded table, for the HTML that is built in advance. */
export function RecordedReview({ recorded }: { recorded: ReviewTable }) {
  const findings = indexFindings(recorded);
  const shared = { table: recorded, findings, onSelect: doNothing, onRead: doNothing };
  return (
    <Workspace
      split="table"
      target={null}
      marks={[]}
      activeId={null}
      onSelect={doNothing}
      pinned={null}
      isSheetOpen={false}
      onCloseSheet={doNothing}
    >
      <Intro table={recorded} />
      <Findings {...shared} activeKey={null} reading={null} />
    </Workspace>
  );
}

export function ReviewPage({ recorded }: { recorded: ReviewTable }) {
  const review = useQuery(reviewQuery);
  const capabilities = useQuery(capabilitiesQuery);
  const table = review.data ?? recorded;
  const findings = useMemo(() => indexFindings(table), [table]);

  const decide = useDecide();
  const read = useReadContract();
  const [quoteId, setQuoteId] = useState("1");
  const [isSheetOpen, setSheetOpen] = useState(false);

  const chosen = useSearchParams().get("cell");
  const activeKey = chosen && findings.has(chosen) ? chosen : firstFinding(table);
  const finding = activeKey ? findings.get(activeKey) : undefined;
  const column = table.columns.find(({ key }) => key === finding?.columnKey);

  const select = (key: string) => {
    changeAddress({ cell: key }, "replace");
    setQuoteId("1");
    setSheetOpen(true);
    decide.reset();
  };

  const next = activeKey && nextUndecided(table, findings, activeKey);
  const panel = finding && column && (
    <FindingPanel
      key={finding.key}
      finding={finding}
      column={column}
      activeQuote={quoteId}
      onSelectQuote={setQuoteId}
      onDecide={(decision) => decide.mutate({ finding, next: decision })}
      onNext={next ? () => select(next) : null}
      isSaving={decide.isPending}
      problem={decide.error?.message ?? null}
      isReadOnly={!review.data}
    />
  );

  return (
    <Workspace
      split="table"
      target={finding ? targetOf(finding, quoteId) : null}
      marks={finding ? marksOf(finding) : []}
      activeId={quoteId}
      onSelect={setQuoteId}
      pinned={panel}
      above={panel}
      isSheetOpen={isSheetOpen}
      onCloseSheet={() => setSheetOpen(false)}
    >
      <Intro table={table} />
      {review.isError && (
        <div className="px-5 pb-4">
          <Notice title="This is the recorded table">
            The service that keeps your decisions is not responding, so accepting and correcting are
            off.{" "}
            <Button look="quiet" className="-ml-4" onClick={() => void review.refetch()}>
              Try again
            </Button>
          </Notice>
        </div>
      )}
      {read.error && (
        <div className="px-5 pb-4">
          <Notice tone="problem" title={read.error.message} />
        </div>
      )}
      {capabilities.data?.answers === false && table.contracts.some((item) => item.expires_at) && (
        <p className="px-5 pb-4 text-sm text-ink-soft">
          No model is connected to this copy, so an upload cannot be read into the table.
        </p>
      )}
      <Findings
        table={table}
        findings={findings}
        activeKey={activeKey}
        onSelect={select}
        onRead={(id) => read.mutate(id)}
        reading={read.isPending ? read.variables : null}
      />
    </Workspace>
  );
}

function Intro({ table }: { table: ReviewTable }) {
  const total = table.cells.length;
  const decided = table.decisions.length;
  return (
    <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 px-5 pt-6 pb-5 lg:sticky lg:left-0">
      <div className="max-w-xl">
        <h1 className="font-serif text-xl font-semibold">Eight questions, every contract</h1>
        <p className="mt-2 text-sm text-ink-soft">
          The model has read each contract for these terms. You decide: accept a finding, or correct
          it. Your decisions are private to this browser.
        </p>
      </div>
      <div className="flex items-center gap-4">
        <p className="text-sm tabular-nums">
          <span className="font-semibold text-pen">{decided}</span> of {total} checked
        </p>
        <Button onClick={() => download("contract-review.csv", reviewCsv(table))}>
          Download CSV
        </Button>
      </div>
    </div>
  );
}

function Findings(props: Parameters<typeof FindingsTable>[0]) {
  return (
    <>
      <div className="hidden border-t border-rule lg:block">
        <FindingsTable {...props} />
      </div>
      <div className="lg:hidden">
        <FindingsList {...props} />
      </div>
    </>
  );
}

function firstFinding({ contracts, columns }: ReviewTable): string | null {
  return contracts[0] && columns[0] ? findingKey(contracts[0].id, columns[0].key) : null;
}

function marksOf({ cell }: Finding): Mark[] {
  return cell.citations.map((citation, index) => ({
    id: String(index + 1),
    label: String(index + 1),
    description: `Quote ${index + 1}: ${citation.quote}`,
    highlights: citation.highlights,
  }));
}

function targetOf({ key, contract, cell }: Finding, quoteId: string): ReaderTarget {
  const citation = cell.citations[Number(quoteId) - 1];
  return {
    contractId: contract.id,
    title: contract.title,
    clause: citation?.clause ?? null,
    page: citation?.page ?? 1,
    key: `${key} ${quoteId}`,
  };
}

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}
