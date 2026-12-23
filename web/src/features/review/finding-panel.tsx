"use client";

import { type FormEvent, useState } from "react";

import type { ReviewColumn } from "@/api/types";
import { Button } from "@/components/button";
import { CheckIcon, EditIcon } from "@/components/icons";
import { clauseLabel } from "@/lib/contracts";

import { type Finding, valueOf } from "./table-model";
import type { NewDecision } from "./use-decisions";

/** One cell of the table: the finding, its quotes, and the decision about it. */
export function FindingPanel({
  finding,
  column,
  activeQuote,
  onSelectQuote,
  onDecide,
  onNext,
  isSaving,
  problem,
  isReadOnly,
}: {
  finding: Finding;
  column: ReviewColumn;
  activeQuote: string | null;
  onSelectQuote: (id: string) => void;
  onDecide: (next: NewDecision) => void;
  onNext: (() => void) | null;
  isSaving: boolean;
  problem: string | null;
  isReadOnly: boolean;
}) {
  const [isEditing, setEditing] = useState(false);
  const { cell, decision } = finding;
  const value = valueOf(finding);

  const save = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("value")).trim();
    if (!text) return;
    onDecide({ status: "corrected", value: text });
    setEditing(false);
  };

  return (
    <section aria-label="Finding" className="bg-paper lg:border-b lg:border-rule lg:p-5">
      <h2 className="text-sm font-semibold">{column.question}</h2>

      {isEditing ? (
        <form onSubmit={save} className="mt-3">
          <textarea
            name="value"
            aria-label="Corrected value"
            defaultValue={cell.state === "found" || decision ? value : ""}
            maxLength={300}
            rows={2}
            required
            autoFocus
            className="field-sizing-content block w-full rounded-md bg-pen-wash px-3 py-2 font-serif text-base text-pen"
          />
          <div className="mt-2 flex gap-2">
            <Button type="submit" look="primary">
              Save correction
            </Button>
            <Button look="quiet" onClick={() => setEditing(false)}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <>
          <p className={`mt-1.5 font-serif text-base lg:text-lg ${decision ? "text-pen" : ""}`}>
            {value}
          </p>
          {decision?.status === "corrected" && (
            <p className="mt-1 text-sm text-ink-soft">
              The model read: <s className="font-serif">{cell.value ?? "nothing"}</s>
            </p>
          )}
          {cell.state === "unverified" && !decision && (
            <p className="mt-1 text-sm text-strike">
              The model gave “{cell.value}”, but its quote is not in the contract.
            </p>
          )}
          {cell.state === "not_found" && !decision && (
            <p className="mt-1 text-sm text-ink-soft">
              The clauses found for this question do not answer it.
            </p>
          )}
          {cell.citations.map((citation, index) => {
            const id = String(index + 1);
            return (
              <button
                key={id}
                type="button"
                aria-pressed={id === activeQuote}
                onClick={() => onSelectQuote(id)}
                // A phone has room for one quote. The others follow with the buttons below.
                className={`group mt-2 w-full text-left ${id === activeQuote ? "block" : "hidden lg:block"}`}
              >
                <q
                  className={`font-serif text-sm ${id === activeQuote ? "marked" : "text-ink-soft group-hover:text-ink"}`}
                >
                  {citation.quote}
                </q>
                <span className="mt-0.5 block text-xs text-ink-soft">
                  {clauseLabel(citation.clause)}, page {citation.page}
                </span>
              </button>
            );
          })}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {decision ? (
              <Button disabled={isSaving || isReadOnly} onClick={() => onDecide(null)}>
                Undo {decision.status === "accepted" ? "accept" : "correction"}
              </Button>
            ) : (
              <Button
                look="primary"
                disabled={isSaving || isReadOnly}
                onClick={() => onDecide({ status: "accepted" })}
              >
                <CheckIcon />
                Accept
              </Button>
            )}
            <Button disabled={isSaving || isReadOnly} onClick={() => setEditing(true)}>
              <EditIcon />
              Correct
            </Button>
            {onNext && (
              <Button look="quiet" onClick={onNext}>
                <span>
                  Next<span className="max-lg:sr-only"> to check</span>
                </span>
              </Button>
            )}
          </div>
        </>
      )}
      {problem && (
        <p role="alert" className="mt-2 text-sm text-strike">
          {problem}
        </p>
      )}
    </section>
  );
}
