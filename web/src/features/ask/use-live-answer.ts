"use client";

import { startTransition, useCallback, useLayoutEffect, useReducer, useRef } from "react";

import { ApiError, toApiError } from "@/api/client";
import { readEvents } from "@/api/sse";
import type { Answer, AnswerEvent } from "@/api/types";

import { initialLiveState, liveReducer } from "./answer-state";

/**
 * Ask a question and follow the answer while it is written.
 *
 * Only one question runs at a time. A new one aborts the request of the one
 * before, which also stops the model on the server. So does leaving the page or
 * going to another `address`, because the answer would have no place to appear.
 */
export function useLiveAnswer(address: string, onCompleted: (answer: Answer) => void) {
  const [state, dispatch] = useReducer(liveReducer, initialLiveState);
  const run = useRef(0);
  const request = useRef<AbortController | null>(null);

  // A layout effect, so that the next address is never painted with the old answer.
  useLayoutEffect(
    () => () => {
      request.current?.abort();
      dispatch({ type: "cleared" });
    },
    [address],
  );

  const ask = useCallback(
    async (question: string, scope: string[]) => {
      request.current?.abort();
      const controller = new AbortController();
      request.current = controller;
      const current = ++run.current;
      dispatch({ type: "started", run: current, question, scope });
      try {
        const answer = await followAnswer(question, scope, controller.signal, (event) =>
          dispatch({ type: "received", run: current, event }),
        );
        if (current !== run.current) return;
        onCompleted(answer);
        // Next.js applies the new address in a transition. This joins it, so that the
        // finished answer replaces the live one in a single step.
        startTransition(() => dispatch({ type: "cleared" }));
      } catch (error) {
        if (controller.signal.aborted) return;
        dispatch({
          type: "failed",
          run: current,
          error: error instanceof ApiError ? error : connectionLost(),
        });
      }
    },
    [onCompleted],
  );

  const stop = useCallback(() => {
    request.current?.abort();
    dispatch({ type: "stopped", run: run.current });
  }, []);

  return { live: state.live, ask, stop };
}

async function followAnswer(
  question: string,
  scope: string[],
  signal: AbortSignal,
  onEvent: (event: AnswerEvent) => void,
): Promise<Answer> {
  const response = await fetch("/api/answers", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, scope }),
    signal,
  });
  if (!response.ok || !response.body) {
    throw toApiError(await response.json().catch(() => null));
  }
  for await (const data of readEvents(response.body)) {
    const event = JSON.parse(data) as AnswerEvent;
    if (event.type === "completed") return event.answer;
    if (event.type === "failed") throw new ApiError("model_failed", event.message);
    onEvent(event);
  }
  throw connectionLost();
}

function connectionLost(): ApiError {
  return new ApiError("unreachable", "The connection was lost before the answer was complete.");
}
