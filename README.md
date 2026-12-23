# Clausebook

Ask questions about contracts and check every answer. Each statement carries a quote, and the quote
opens highlighted in the source PDF. The server compares every quote with the document. A statement
without a real quote is withheld, and the page says so.

**Live demo: <https://clausebook-beta.vercel.app>**

![A question about insurance, with each statement beside the highlighted clause in the PDF](docs/ask.png)

- **Ask.** Statements appear while the model writes, each one after its quote has been found. Where
  the contracts do not answer a question, the page says what is missing.
- **Review.** Twenty contracts against eight topics. Accept or correct each finding, and take the
  result away as a CSV file.
- **Contracts.** The clauses of each contract, and a place to add your own PDF. An upload is visible
  only in your browser and is deleted after 24 hours.
- **Evaluation.** What the search and the answers scored against labels by lawyers, with every
  question, including the results that are not flattering.
- **Connect.** The same search and quote check as an [MCP](https://modelcontextprotocol.io) server.

![The review table with a finding, its quotes and the highlighted clause](docs/review.png)

This is a personal project. The contracts are real public filings from the CUAD dataset. The prepared
answers and the evaluation results were recorded from real model runs and are labelled as recordings.
It is not legal advice.

## Run it

Needs Node 24 or later, [uv](https://docs.astral.sh/uv/) and about 2 GB of disk space. uv brings the
right Python, and a private Postgres runs from the project folder.

```sh
make setup   # install, start Postgres, index the contracts
make dev     # http://localhost:4105
make check   # what CI runs, except the browser test
```

Without an API key the app shows the recorded answers, and a new question finds passages without
writing an answer. Set `ANTHROPIC_API_KEY` in `api/.env` to ask new questions. For local development
only, `USE_CLAUDE_LOGIN=true` uses your own Claude Code login; the recordings here were made that way.
The default model, Claude Opus 5.6, requires that Anthropic may keep requests for 30 days, so do not
add confidential contracts.

`docker compose up --build` starts the same app in containers. CI does this on every push and runs a
search through it.

The demo is two Vercel projects from this repository, with the root folders `api` and `web`, and a Neon
database. The API needs `DATABASE_URL`, `HASH_SECRET`, `SECURE_COOKIES=true`, `TRUSTED_PROXY_HOPS=1`,
`MCP_ALLOWED_HOSTS` and `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`, because the search models are in the bundle.
The web project needs `API_URL`. Run `clausebook migrate` and `clausebook seed` once against the database.

## How it works

```mermaid
flowchart LR
  B[Browser] -->|pages, PDFs, recorded answers| W[Next.js]
  B -->|/api, same origin| W --> A[FastAPI]
  M[MCP client] --> A
  A --> P[(Postgres<br>pgvector)]
  A --> C[Claude]
```

A PDF is read into words with their positions and split along its own clause numbers. A question is
first limited to the contracts it names, then searched by keyword and by meaning, and the best
candidates are reranked by a small local model. Claude receives 8 passages of one contract, or up to
2 of each when all are searched, and answers in a small markup. The server parses and checks that
markup while it streams.
More in [docs/architecture.md](docs/architecture.md).

## Measured

On 12 contracts that were not used for tuning. The method, the limits of these numbers and all other
results are in [docs/quality.md](docs/quality.md).

| | This app | Baseline: fixed-length chunks, vector search |
|---|---|---|
| Lawyers' passages found in the first 8 results (232 questions) | 83% | 59% |
| Correct answers (24 questions with an answer) | 18, and 3 partly | 13, and 5 partly |
| Says that there is no answer (12 questions without one) | 11 | 10 |
| First checked statement, median | 2.5 s | 2.0 s |
| Model cost per question, mean | $0.024 | $0.024 |

Most of the gain comes from limiting the search to the contract that the question names. Hybrid search
was not better than vector search alone on these contracts.

## Decisions

1. **The server checks quotes itself**, letter by letter, instead of trusting the citations of the
   model API. The check works with any model and also covers MCP clients. It proves that the words are
   in the contract, not that the statement follows from them. [ADR 1](docs/adr/0001-check-quotes-on-the-server.md)
2. **Two services, Next.js and FastAPI.** Python has the better libraries for PDFs and local models.
   The price is a second toolchain and a contract between the two, which CI checks. [ADR 2](docs/adr/0002-two-services.md)
3. **Exact vector search**, no approximate index. At this size it takes about 2 ms and never misses a
   passage. [ADR 3](docs/adr/0003-exact-search.md)
4. **Find the contract first, then rerank.** Both steps were kept because they raised the measured
   score. The rerank adds about 0.1 s and most of the CPU load. [ADR 4](docs/adr/0004-route-then-rerank.md)
5. **Recorded answers are part of the app**, so it is useful without a key or while the API is down.
   They have to be recorded again when the prompt changes. [ADR 5](docs/adr/0005-recorded-answers.md)

## Known limits

- English PDFs with selectable text only. Scans are refused.
- A true quote can still support a wrong conclusion. Numbers that no quote contains are flagged; other
  mistakes are for the reader to catch, which is why the source is always beside the statement.
- The clause names of some old filings are read wrongly, and the splitter does not know every style of
  numbering.
- The answer scores come from 36 questions graded by a second model. No person has checked the grades.

More in [docs/quality.md](docs/quality.md). The work is listed in [docs/tasks.md](docs/tasks.md).

## Licence

MIT. Data, models and fonts have their own licences: see [CREDITS.md](CREDITS.md).
