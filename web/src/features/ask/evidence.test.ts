import { expect, it } from "vitest";

import type { Statement } from "@/api/types";

import { evidenceOf, marksIn, onlyContract } from "./evidence";

const cites = (...ids: string[]): Statement => ({
  text: "",
  removed_quotes: 0,
  citations: ids.map((id) => ({
    document_id: id,
    document_title: `Title of ${id}`,
    clause: "1",
    page: 1,
    quote: "quote",
    start: 0,
    end: 5,
    highlights: [],
  })),
});

const evidence = evidenceOf([cites("a", "b"), cites("a")]);

it("numbers every quote by its statement", () => {
  expect(evidence.map(({ id }) => id)).toEqual(["1.1", "1.2", "2.1"]);
});

it("marks only the quotes of the open contract, labelled with the statement", () => {
  expect(marksIn("a", evidence).map(({ id, label }) => [id, label])).toEqual([
    ["1.1", "1"],
    ["2.1", "2"],
  ]);
});

it("knows when an answer rests on a single contract", () => {
  expect(onlyContract(evidence)).toBeNull();
  expect(onlyContract(evidenceOf([cites("a"), cites("a")]))).toBe("Title of a");
});
