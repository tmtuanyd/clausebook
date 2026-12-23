import { expect, it } from "vitest";

import { clauseLabel, contractFileUrl } from "./contracts";

it("reads a clause path as a reference", () => {
  expect(clauseLabel("10. Insurance / 10.05 / (c)")).toBe("10. Insurance, 10.05 (c)");
  expect(clauseLabel("15 / 15.2")).toBe("Section 15, 15.2");
  expect(clauseLabel("1. Definitions / d")).toBe("1. Definitions (d)");
  expect(clauseLabel("d")).toBe("Paragraph d");
  expect(clauseLabel("Statement of work")).toBe("Statement of work");
});

it("serves prepared contracts as static files and uploads through the API", () => {
  expect(contractFileUrl("bluefly-ibm")).toBe("/contracts/bluefly-ibm.pdf");
  expect(contractFileUrl("u-1234")).toBe("/api/contracts/u-1234/file");
});
