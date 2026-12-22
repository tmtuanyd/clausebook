import createClient from "openapi-fetch";

import type { paths } from "./schema";
import type { ErrorBody, ErrorCode } from "./types";

/** Paths, parameters and bodies are checked against the API's own schema at compile time. */
export const api = createClient<paths>({ baseUrl: "" });

/** The only error type the interface handles. `message` is written for people. */
export class ApiError extends Error {
  constructor(
    readonly code: ErrorCode,
    message: string,
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const UNREACHABLE = "The search service is not responding. The prepared answers still work.";

function isErrorBody(value: unknown): value is ErrorBody {
  return typeof value === "object" && value !== null && "error" in value;
}

export function toApiError(body: unknown): ApiError {
  // A proxy in front of a stopped API answers with its own page, not with our error shape.
  if (!isErrorBody(body)) return new ApiError("unreachable", UNREACHABLE);
  return new ApiError(body.error.code, body.error.message, body.error.request_id);
}

/** Unwrap a result of `api`, turning every kind of failure into an `ApiError`. */
export async function unwrap<Data>(
  request: Promise<{ data?: Data; error?: unknown; response: Response }>,
): Promise<Data> {
  let result;
  try {
    result = await request;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("unreachable", UNREACHABLE);
  }
  if (!result.response.ok) throw toApiError(result.error);
  return result.data as Data;
}
