import { queryOptions } from "@tanstack/react-query";

import { api, ApiError, unwrap } from "./client";
import type { Answer } from "./types";

/** Which answer the page shows: one of the prepared ones, or one the API has stored. */
export interface AnswerRef {
  kind: "recorded" | "saved";
  id: string;
}

export const answerQuery = ({ kind, id }: AnswerRef) =>
  queryOptions({
    queryKey: ["answer", kind, id],
    queryFn: ({ signal }) =>
      kind === "recorded"
        ? recordedAnswer(id, signal)
        : unwrap(
            api.GET("/api/answers/{answer_id}", { params: { path: { answer_id: id } }, signal }),
          ),
    staleTime: Infinity,
  });

async function recordedAnswer(id: string, signal: AbortSignal): Promise<Answer> {
  const response = await fetch(`/recorded/${encodeURIComponent(id)}.json`, { signal });
  if (!response.ok) throw new ApiError("not_found", "There is no prepared question at this link.");
  return (await response.json()) as Answer;
}

export const capabilitiesQuery = queryOptions({
  queryKey: ["capabilities"],
  queryFn: ({ signal }) => unwrap(api.GET("/api/capabilities", { signal })),
  staleTime: 60_000,
});

export const contractsQuery = queryOptions({
  queryKey: ["contracts"],
  queryFn: ({ signal }) => unwrap(api.GET("/api/contracts", { signal })),
  staleTime: 60_000,
});

export const clausesQuery = (contractId: string) =>
  queryOptions({
    queryKey: ["clauses", contractId],
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/api/contracts/{contract_id}/clauses", {
          params: { path: { contract_id: contractId } },
          signal,
        }),
      ),
    staleTime: Infinity,
  });

export const highlightsQuery = (contractId: string, start: number, end: number) =>
  queryOptions({
    queryKey: ["highlights", contractId, start, end],
    queryFn: async ({ signal }) => {
      const found = await unwrap(
        api.GET("/api/contracts/{contract_id}/highlights", {
          params: { path: { contract_id: contractId }, query: { start, end } },
          signal,
        }),
      );
      return found.highlights;
    },
    staleTime: Infinity,
  });

export const searchQuery = (question: string, scope: string[]) =>
  queryOptions({
    queryKey: ["search", question, scope],
    queryFn: ({ signal }) => unwrap(api.POST("/api/search", { body: { question, scope }, signal })),
    staleTime: Infinity,
  });

export const reviewQuery = queryOptions({
  queryKey: ["review"],
  queryFn: ({ signal }) => unwrap(api.GET("/api/review", { signal })),
  staleTime: 60_000,
});
