"use client";

import type { Statement, WithheldStatement } from "@/api/types";
import { clauseLabel } from "@/lib/contracts";
import { plural } from "@/lib/format";

import type { PartialAnswer } from "./answer-state";
import { type Evidence, evidenceOf, onlyContract } from "./evidence";

const row = "grid grid-cols-[1.75rem_minmax(0,1fr)] gap-x-3 lg:grid-cols-[2rem_minmax(0,1fr)]";

/** The statements of an answer, each with the quotes it rests on. */
export function AnswerSheet({
  answer,
  isWriting,
  activeId,
  onSelect,
}: {
  answer: PartialAnswer;
  isWriting: boolean;
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  const evidence = evidenceOf(answer.statements);
  const contract = onlyContract(evidence);
  return (
    <div>
      {contract && (
        <p className="mb-5 text-sm text-ink-soft">
          From the <span className="font-semibold text-ink">{contract}</span>
        </p>
      )}
      <ol className="space-y-6">
        {answer.statements.map((statement, index) => (
          <StatementItem
            key={index}
            number={index + 1}
            statement={statement}
            evidence={evidence.filter((item) => item.statement === index + 1)}
            namesContract={!contract}
            activeId={activeId}
            onSelect={onSelect}
          />
        ))}
      </ol>
      {isWriting && (
        <div className={`${row} mt-6`}>
          <span className="pt-0.5 text-right font-serif text-lg text-ink-soft">
            {answer.statements.length + 1}
          </span>
          {answer.draft ? (
            <p className="font-serif text-lg text-ink-soft">{answer.draft}</p>
          ) : (
            <span className="mt-3 h-2.5 w-40 animate-wait rounded-full bg-rule" />
          )}
        </div>
      )}
      {answer.missing.length > 0 && (
        <section className={`${row} mt-8 border-t border-rule pt-6`}>
          <span aria-hidden="true" className="text-right font-serif text-lg text-ink-soft">
            ?
          </span>
          <div>
            <h2 className="text-sm font-semibold">Not found in the contracts</h2>
            {answer.missing.map((text) => (
              <p key={text} className="mt-1 font-serif text-base">
                {text}
              </p>
            ))}
            <p className="mt-1.5 text-xs text-ink-soft">
              The model’s own words. A gap has no passage that could prove it.
            </p>
          </div>
        </section>
      )}
      {answer.withheld.length > 0 && <Withheld statements={answer.withheld} />}
    </div>
  );
}

function StatementItem({
  number,
  statement,
  evidence,
  namesContract,
  activeId,
  onSelect,
}: {
  number: number;
  statement: Statement;
  evidence: Evidence[];
  namesContract: boolean;
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  const isActive = evidence.some(({ id }) => id === activeId);
  return (
    <li className={row}>
      <span
        aria-hidden="true"
        className={`mt-0.5 grid h-7 min-w-7 place-items-center justify-self-end rounded-sm font-serif text-base tabular-nums transition-colors ${
          isActive ? "bg-marker font-semibold text-on-marker" : "text-ink-soft"
        }`}
      >
        {number}
      </span>
      <div className="min-w-0">
        <p className="font-serif text-lg">{statement.text}</p>
        {evidence.map(({ id, citation }) => (
          <Quote
            key={id}
            isActive={id === activeId}
            quote={citation.quote}
            source={`${namesContract ? `${citation.document_title}, ` : ""}${clauseLabel(citation.clause)}, page ${citation.page}`}
            onSelect={() => onSelect(id)}
          />
        ))}
        {!!statement.unsupported_figures?.length && (
          <p className="mt-2 text-sm font-medium text-strike">
            Check this: the quoted text does not contain {statement.unsupported_figures.join(", ")}.
          </p>
        )}
        {statement.removed_quotes > 0 && (
          <p className="mt-2 text-sm text-ink-soft">
            {plural(statement.removed_quotes, "other quote")} could not be found in the source and{" "}
            {statement.removed_quotes === 1 ? "was" : "were"} removed.
          </p>
        )}
      </div>
    </li>
  );
}

function Quote({
  isActive,
  quote,
  source,
  onSelect,
}: {
  isActive: boolean;
  quote: string;
  source: string;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={isActive}
      className="group mt-2 block w-full rounded-sm py-1 text-left"
    >
      <span
        className={`font-serif text-sm transition-colors ${
          isActive ? "block" : "block truncate text-ink-soft group-hover:text-ink"
        }`}
      >
        <q
          data-thread-start={isActive ? "" : undefined}
          className={isActive ? "marked animate-mark" : ""}
        >
          {quote}
        </q>
      </span>
      <span
        className={`mt-1 block text-xs ${
          isActive ? "text-ink" : "text-ink-soft group-hover:text-pen group-hover:underline"
        }`}
      >
        {source}
      </span>
    </button>
  );
}

const reasons: Record<WithheldStatement["reason"], string> = {
  no_quote: "It came without a quote.",
  quote_not_found: "Its quote is not in the passages.",
  quote_too_short: "Its quote is too short to prove anything.",
};

function Withheld({ statements }: { statements: WithheldStatement[] }) {
  return (
    <details className="mt-6 border-t border-rule pt-4 text-sm">
      <summary className="font-semibold text-strike">
        {plural(statements.length, "statement")} withheld after the check
      </summary>
      <ul className="mt-3 space-y-3">
        {statements.map((statement, index) => (
          <li key={index}>
            <p className="font-serif text-base line-through decoration-strike/60">
              {statement.text}
            </p>
            <p className="text-ink-soft">{reasons[statement.reason]}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}
