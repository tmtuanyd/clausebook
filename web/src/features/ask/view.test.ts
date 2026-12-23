import { expect, it } from "vitest";

import { viewFrom } from "./view";

const view = (query: string) => viewFrom(new URLSearchParams(query), "first");

it("shows the first prepared answer for an empty address", () => {
  expect(view("")).toEqual({
    answer: { kind: "recorded", id: "first" },
    search: null,
    scope: "",
    selected: null,
  });
});

it("reads a prepared answer, a saved answer and a selected quote", () => {
  expect(view("q=renewal&c=2.1")).toMatchObject({
    answer: { kind: "recorded", id: "renewal" },
    selected: "2.1",
  });
  expect(view("a=0b1c&in=bluefly-ibm").answer).toEqual({ kind: "saved", id: "0b1c" });
});

it("starts with an empty question for a contract, and with a search for its words", () => {
  expect(view("in=bluefly-ibm")).toMatchObject({ answer: null, scope: "bluefly-ibm" });
  expect(view("find=late fees")).toMatchObject({ search: "late fees" });
});
