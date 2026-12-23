import type { ApiError } from "@/api/client";
import type { Answer, AnswerEvent, Passage, Statement, WithheldStatement } from "@/api/types";

/** What has arrived of an answer so far. */
export interface PartialAnswer {
  question: string;
  /** Contracts the visitor chose. Empty means all. */
  scope: string[];
  searched: string[];
  passages: Passage[];
  statements: Statement[];
  withheld: WithheldStatement[];
  missing: string[];
  /** The statement being written. Not checked yet, so it is shown differently. */
  draft: string;
}

export type LiveAnswer =
  | { status: "idle" }
  | ({ status: "searching" | "writing" | "stopped" } & PartialAnswer)
  | ({ status: "failed"; error: ApiError } & PartialAnswer);

export type LiveAction =
  | { type: "started"; run: number; question: string; scope: string[] }
  | { type: "received"; run: number; event: AnswerEvent }
  | { type: "stopped"; run: number }
  | { type: "failed"; run: number; error: ApiError }
  | { type: "cleared" };

export interface LiveState {
  /** Which question the state belongs to. Events of any other run are ignored. */
  run: number;
  live: LiveAnswer;
}

export const initialLiveState: LiveState = { run: 0, live: { status: "idle" } };

export function liveReducer(state: LiveState, action: LiveAction): LiveState {
  if (action.type === "started") {
    return {
      run: action.run,
      live: {
        status: "searching",
        question: action.question,
        scope: action.scope,
        searched: [],
        passages: [],
        statements: [],
        withheld: [],
        missing: [],
        draft: "",
      },
    };
  }
  if (action.type === "cleared") return { ...state, live: { status: "idle" } };

  const { live } = state;
  // An aborted request can still deliver what was already on its way.
  const isStale = action.run !== state.run;
  if (isStale || (live.status !== "searching" && live.status !== "writing")) return state;

  switch (action.type) {
    case "stopped":
      return { ...state, live: { ...live, status: "stopped", draft: "" } };
    case "failed":
      return { ...state, live: { ...live, status: "failed", draft: "", error: action.error } };
    case "received":
      return { ...state, live: { ...live, ...receive(live, action.event) } };
  }
}

function receive(
  live: PartialAnswer,
  event: AnswerEvent,
): Partial<PartialAnswer> & { status?: "writing" } {
  switch (event.type) {
    case "passages":
      return { status: "writing", searched: event.searched, passages: event.passages };
    case "draft":
      return { draft: live.draft + event.text };
    case "statement":
      return { draft: "", statements: [...live.statements, event.statement] };
    case "withheld":
      return { draft: "", withheld: [...live.withheld, event.withheld] };
    case "missing":
      return { draft: "", missing: [...live.missing, event.text] };
    case "completed":
    case "failed":
      // The hook ends the run on these two.
      return {};
  }
}

/** A finished answer in the same shape, so that both are drawn by the same component. */
export function asPartial(answer: Answer): PartialAnswer {
  return {
    question: answer.question,
    scope: answer.scope,
    searched: answer.searched,
    passages: answer.passages,
    statements: answer.statements,
    withheld: answer.withheld,
    missing: answer.missing ? [answer.missing] : [],
    draft: "",
  };
}
