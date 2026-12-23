import type { Answer } from "@/api/types";
import { formatDate, formatSeconds, formatUsd, plural } from "@/lib/format";

const origins: Record<Answer["origin"], string> = {
  recorded: "Recorded from a real run",
  saved: "Saved from an earlier run of the same question",
  live: "Written",
};

/** Where an answer comes from, what was checked, and what it took. */
export function Provenance({ answer }: { answer: Answer }) {
  const quotes = answer.statements.flatMap((statement) => statement.citations).length;
  const { timing, usage } = answer;
  return (
    <footer className="mt-10 border-t border-rule pt-5 text-sm text-ink-soft">
      {origins[answer.origin]} on {formatDate(answer.created_at)} with {answer.model}.{" "}
      {quotes > 0 &&
        `${quotes === 1 ? "The quote was" : `All ${quotes} quotes were`} found word for word in the source by the server. `}
      {plural(answer.searched.length, "contract")} searched in {formatSeconds(timing.retrieval_ms)},{" "}
      {timing.first_statement_ms !== null &&
        `first statement after ${formatSeconds(timing.first_statement_ms)}, `}
      complete after {formatSeconds(timing.total_ms)}. The model cost was{" "}
      {formatUsd(usage.cost_usd)}.
    </footer>
  );
}
