/** Names for the generated schema types. Nothing is declared twice: the API owns the shapes. */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Answer = Schemas["Answer"];
export type AnswerEvent = Schemas["AnswerEventMessage"];
export type Capabilities = Schemas["Capabilities"];
export type Citation = Schemas["Citation"];
export type ClauseSummary = Schemas["ClauseSummary"];
export type Contract = Schemas["Contract"];
export type Decision = Schemas["Decision"];
export type PageHighlight = Schemas["PageHighlight"];
export type Passage = Schemas["Passage"];
export type ReviewCell = Schemas["ReviewCell"];
export type ReviewColumn = Schemas["ReviewColumnInfo"];
export type ReviewTable = Schemas["ReviewTable"];
export type SearchResponse = Schemas["SearchResponse"];
export type Statement = Schemas["Statement"];
export type WithheldStatement = Schemas["WithheldStatement"];
export type ErrorBody = Schemas["ErrorBody"];
export type ErrorCode = Schemas["ErrorDetail"]["code"] | "unreachable";
