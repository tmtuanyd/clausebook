"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api, unwrap } from "@/api/client";
import { reviewQuery } from "@/api/queries";
import type { Decision, ReviewTable } from "@/api/types";

import { type Finding, withDecision } from "./table-model";

/** `null` takes a decision back. */
export type NewDecision = { status: "accepted" } | { status: "corrected"; value: string } | null;

/**
 * Save what a person decided. The table changes at once and goes back if the server
 * refuses, which it does when the same cell was changed in another tab.
 */
export function useDecide() {
  const client = useQueryClient();
  const change = (update: (table: ReviewTable) => ReviewTable) =>
    client.setQueryData(reviewQuery.queryKey, (table) => table && update(table));

  return useMutation({
    mutationFn: async ({ finding, next }: { finding: Finding; next: NewDecision }) => {
      const path = { contract_id: finding.contract.id, column_key: finding.columnKey };
      const expected_version = finding.decision?.version ?? 0;
      if (next) {
        return unwrap(
          api.PUT("/api/review/{contract_id}/{column_key}", {
            params: { path },
            body: { ...next, expected_version },
          }),
        );
      }
      await unwrap(
        api.DELETE("/api/review/{contract_id}/{column_key}", {
          params: { path, query: { expected_version } },
        }),
      );
      return null;
    },
    onMutate: async ({ finding, next }) => {
      // A table that was requested earlier must not overwrite this change.
      await client.cancelQueries({ queryKey: reviewQuery.queryKey });
      const expected: Decision | null = next && {
        document_id: finding.contract.id,
        column_key: finding.columnKey,
        status: next.status,
        value: next.status === "corrected" ? next.value : null,
        version: (finding.decision?.version ?? 0) + 1,
        updated_at: new Date().toISOString(),
      };
      change((table) => withDecision(table, finding.cell, expected));
    },
    onSuccess: (decision, { finding }) =>
      change((table) => withDecision(table, finding.cell, decision)),
    onError: (_error, { finding }) => {
      change((table) => withDecision(table, finding.cell, finding.decision));
      void client.invalidateQueries({ queryKey: reviewQuery.queryKey });
    },
  });
}

/** Let the model read an uploaded contract into the table. */
export function useReadContract() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (contractId: string) =>
      unwrap(
        api.POST("/api/review/{contract_id}", { params: { path: { contract_id: contractId } } }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: reviewQuery.queryKey }),
  });
}
