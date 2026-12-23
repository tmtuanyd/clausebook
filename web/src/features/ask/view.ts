import type { AnswerRef } from "@/api/queries";
import type { ErrorCode } from "@/api/types";

/** What the ask page shows. All of it comes from the address, so every view can be shared. */
export interface AskView {
  /** Null for a new question about one contract. */
  answer: AnswerRef | null;
  /** A passage search in place of an answer. */
  search: string | null;
  /** Contract to search, or empty for all of them. */
  scope: string;
  /** The selected quote ("2.1") or passage ("p3"). */
  selected: string | null;
}

export function viewFrom(params: Pick<URLSearchParams, "get">, first: string): AskView {
  const saved = params.get("a");
  const prepared = params.get("q");
  const scope = params.get("in") ?? "";
  return {
    answer: saved ? { kind: "saved", id: saved } : preparedRef(prepared ?? (scope ? null : first)),
    search: params.get("find"),
    scope,
    selected: params.get("c"),
  };
}

const preparedRef = (id: string | null): AnswerRef | null => (id ? { kind: "recorded", id } : null);

/** Refusals that a search without a model can still help with. */
export const suggestsSearch = (code: ErrorCode) =>
  code === "answers_unavailable" ||
  code === "daily_limit_reached" ||
  code === "budget_spent" ||
  code === "busy" ||
  code === "model_failed";
