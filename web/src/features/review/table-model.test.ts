import { describe, expect, it } from "vitest";

import type { Decision, ReviewCell, ReviewTable } from "@/api/types";

import { csvField, reviewCsv } from "./csv";
import { indexFindings, nextUndecided, valueOf, withDecision } from "./table-model";

const contract = (id: string) => ({
  id,
  title: `Contract ${id}`,
  kind: "Supply",
  page_count: 1,
  clause_count: 1,
  expires_at: null,
});
const cell = (id: string, column: string, value: string | null): ReviewCell => ({
  document_id: id,
  column_key: column,
  state: value ? "found" : "not_found",
  value,
  citations: [],
  model: "m",
});
const decision = (id: string, column: string, value: string | null): Decision => ({
  document_id: id,
  column_key: column,
  status: value ? "corrected" : "accepted",
  value,
  version: 1,
  updated_at: "2026-01-01T00:00:00Z",
});

const table: ReviewTable = {
  columns: [
    { key: "law", label: "Law", question: "" },
    { key: "term", label: "Term", question: "" },
  ],
  contracts: [contract("a"), contract("b")],
  cells: [cell("a", "law", "Ohio"), cell("a", "term", null), cell("b", "law", "Utah")],
  decisions: [decision("a", "law", "Texas")],
};

describe("review table", () => {
  it("prefers a correction to what the model read", () => {
    const findings = [...indexFindings(table).values()];
    expect(findings.map(valueOf)).toEqual(["Texas", "Not found", "Utah"]);
  });

  it("goes to the next open finding, past gaps, and starts over at the end", () => {
    const findings = indexFindings(table);
    expect(nextUndecided(table, findings, "a.law")).toBe("a.term");
    expect(nextUndecided(table, findings, "a.term")).toBe("b.law");
    expect(nextUndecided(table, findings, "b.law")).toBe("a.term");
  });

  it("replaces or removes only the decision of one cell", () => {
    const place = { document_id: "a", column_key: "law" };
    expect(withDecision(table, place, decision("a", "law", null)).decisions).toEqual([
      decision("a", "law", null),
    ]);
    expect(withDecision(table, place, null).decisions).toEqual([]);
  });
});

describe("CSV", () => {
  it("has one row per finding", () => {
    expect(reviewCsv(table).split("\r\n")).toHaveLength(4);
  });

  it("quotes text and keeps contract text from running as a formula", () => {
    expect(csvField('a "b", c')).toBe('"a ""b"", c"');
    expect(csvField('=HYPERLINK("x")')).toBe(`"'=HYPERLINK(""x"")"`);
  });
});
