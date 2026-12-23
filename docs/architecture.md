# Architecture

## Context

One person reads contracts and wants answers that can be checked. Two others use the same
services: a developer who runs the evaluation, and an AI client that connects over MCP.
There are no accounts. A random token in an HTTP-only cookie separates one browser from another.

## Components

```mermaid
flowchart TB
  subgraph web [web: Next.js 16, React 19]
    pages[Static pages] --> features[features: ask, review, contracts, evaluation]
    features --> reader[features/reader: pdf.js, highlights]
    features --> client[api: generated types, SSE reader]
  end
  subgraph api [api: Python 3.13, FastAPI]
    routes[http/routes] --> services
    mcp[mcp_server] --> services
    services[services: ingestion, retrieval, answering, citations, review, limits]
    services --> domain[domain: clauses, routing, fusion, parser, verification]
    services --> db[db: SQL]
    services --> llm[llm: LanguageModel]
    services --> embeddings[embeddings: ONNX models]
    services --> pdf[pdf: PDFium in its own process]
  end
  client -->|/api through a rewrite| routes
  db --> postgres[(Postgres 18, pgvector)]
  llm --> claude[Claude Messages API]
  data[(data: contracts, recordings, eval results)] --> pages
  data --> services
```

- `domain` has no I/O and no framework. It holds the rules worth testing alone: how a contract is
  split, whether a quote is real, how two rankings are combined.
- `services` coordinate. Routes and MCP tools only translate between the protocol and a service.
- `llm/base.py` defines `LanguageModel`, with one method. There are two real implementations (API key,
  local Claude login), and the tests use a scripted one.
- `api/openapi.json` is generated from the routes, and `web/src/api/schema.d.ts` from that file. CI
  fails if either is out of date, so the two services cannot disagree about a field.
- `data/` is the single source of the contracts, recordings and results. The web build copies what it
  needs, so the prepared answers do not depend on the API.

## Asking a question

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant P as Postgres
  participant C as Claude
  B->>A: POST /api/answers
  A->>P: which contracts are visible, and which does the question name
  A->>P: keyword search and vector search
  A->>A: combine the ranks, rerank
  A->>P: take one question and the expected cost from the daily limits
  A-->>B: passages
  A->>C: passages and question
  loop as the model writes
    C-->>A: text
    A-->>B: draft, shown in grey
    A->>A: is the quote in a passage?
    A->>P: positions of the quoted words
    A-->>B: checked statement, or withheld
  end
  A->>P: correct the cost, save the answer
  A-->>B: completed answer
```

Everything that can be refused is refused before the first event, with a normal status code. Later
failures are events, because the status has been sent by then. If the visitor presses Stop, the browser
aborts the request. The API notices the disconnect, and closing the generators ends the model request
too. Checked statements stay on the page.

## Reading a PDF

1. A separate process reads each word and its box with PDFium. An uploaded file is hostile input for a
   large C++ library, so a crash or a hang costs that process only.
2. `domain/clauses.py` splits the text at clause numbers and headings, joins short neighbours and cuts
   long blocks at a sentence end. Each passage keeps its character range in the document.
3. Each passage is embedded together with the contract title and clause path.
4. The document, pages and passages are stored in one transaction. A half-read contract is never
   visible.

A quote found at characters 12,040 to 12,102 is turned into boxes by looking up the words in that range.
The boxes are fractions of the page, so they fit at any zoom.

## State in the browser

| State | Where it lives |
|---|---|
| Which answer, quote, contract or table cell is open | The address, so every view can be shared and Back works |
| Contracts, saved answers, limits, decisions | TanStack Query |
| The answer being written | A reducer over the stream events (`features/ask/answer-state.ts`) |
| Theme | `localStorage`, applied before the first paint |

Pages are prerendered with the first prepared answer in the HTML. pdf.js is loaded afterwards, and only
the pages near the visible part are drawn.

## Tables

`documents`, `pages` and `chunks` hold the contracts. `review_cells` holds what the model read, and
`review_decisions` what a visitor decided, so one never overwrites the other. `answers` keeps finished
answers for their links and for repeated questions. `daily_usage` counts questions and money. Rules such
as "an upload always has an owner, a file and an expiry" are constraints in
`api/migrations/versions/0001_initial.py`.
