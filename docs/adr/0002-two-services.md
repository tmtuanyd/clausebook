# 2. Two services: Next.js and FastAPI

**Status:** accepted

## Context

The product needs a fast reading interface, and also PDF parsing, local embedding and reranking models, and
an evaluation harness.

## Options

1. Next.js only, with route handlers.
2. Next.js with a Python service.
3. A Python service that also renders the pages.

## Decision

Option 2. PDFium bindings, ONNX models, numpy and the evaluation tools are mature in Python. The interface
needs client state, streaming and pdf.js, where React is stronger. Model work also needs a long-lived
process with 600 MB of memory, which does not suit short serverless functions.

The browser talks to one origin. Next.js forwards `/api` to FastAPI, so the cookie stays first-party and no
CORS rules are needed.

## Costs

- Two languages, two lockfiles, two CI jobs, two deployments.
- An extra network hop. It also had a trap: the proxy compressed the event stream and delivered it in one
  piece. The API now sends `no-transform`.
- The types cross a language border. They are generated from the OpenAPI schema and CI compares them, but the
  stream events needed care to be part of the schema at all.
- The proxy target is fixed when the web app is built.
- Visitor addresses arrive through a proxy that adds nothing to `X-Forwarded-For`, so the limit per address is
  only reliable if the API cannot be reached directly.

## Revisit when

The local models are replaced by hosted ones. Without them and with a small PDF reader in TypeScript, one
Next.js app would be simpler.
