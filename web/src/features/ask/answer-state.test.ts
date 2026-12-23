import { describe, expect, it } from "vitest";

import { ApiError } from "@/api/client";
import type { Statement } from "@/api/types";

import { initialLiveState, type LiveAction, liveReducer } from "./answer-state";

const statement: Statement = {
  text: "Notice is 30 days.",
  citations: [],
  unsupported_figures: [],
  removed_quotes: 0,
};

const play = (...actions: LiveAction[]) => actions.reduce(liveReducer, initialLiveState).live;
const started: LiveAction = {
  type: "started",
  run: 1,
  question: "How long is the notice?",
  scope: [],
};
const draft = (run: number, text: string): LiveAction => ({
  type: "received",
  run,
  event: { type: "draft", text },
});

describe("liveReducer", () => {
  it("collects draft text and replaces it with the checked statement", () => {
    const writing = [started, draft(1, "Notice is "), draft(1, "30 days.")];
    expect(play(...writing)).toMatchObject({ draft: "Notice is 30 days.", statements: [] });
    expect(
      play(...writing, { type: "received", run: 1, event: { type: "statement", statement } }),
    ).toMatchObject({ draft: "", statements: [statement] });
  });

  it("ignores events of a question that was replaced", () => {
    const next: LiveAction = { type: "started", run: 2, question: "Who can assign it?", scope: [] };
    expect(play(started, next, draft(1, "late"))).toMatchObject({
      question: "Who can assign it?",
      draft: "",
    });
  });

  it("keeps checked statements but drops unchecked text when stopped or failed", () => {
    const partial: LiveAction[] = [
      started,
      { type: "received", run: 1, event: { type: "statement", statement } },
      draft(1, "Half a sent"),
    ];
    const error = new ApiError("unreachable", "Lost");
    expect(play(...partial, { type: "stopped", run: 1 })).toMatchObject({
      status: "stopped",
      statements: [statement],
      draft: "",
    });
    expect(play(...partial, { type: "failed", run: 1, error })).toMatchObject({
      status: "failed",
      statements: [statement],
      draft: "",
      error,
    });
  });

  it("does not change after it has been stopped", () => {
    const stopped: LiveAction = { type: "stopped", run: 1 };
    expect(play(started, stopped, draft(1, "late"))).toMatchObject({
      status: "stopped",
      draft: "",
    });
  });
});
