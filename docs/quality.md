# Quality

## Tests

| Level | What it covers | Command |
|---|---|---|
| Domain, Python | Splitting, quote matching, parser, routing, fusion. No I/O | `cd api && uv run pytest` |
| Service, Python | The real HTTP app with real Postgres and real local models. Only Claude is scripted, so tests can make it lie, stop halfway or obey an injected order | same |
| Model client, Python | The real Anthropic SDK against a local server that speaks its streaming format: retries, refusal, cut-off, cancelled request | same |
| MCP, Python | A real MCP client over stdio and over HTTP | same |
| Logic, TypeScript | Stream reducer, SSE reader, table filters, highlights | `cd web && npm test` |
| Browser | The production build at 1440 px and 390 px: choose a question, open a quote, compare the marked place with the text under it, stop a running answer | `cd web && npm run e2e` |

Types are strict on both sides (`mypy --strict`, TypeScript `strict` without `any`). CI also regenerates the API
schema and the client types and fails if the committed files differ.

Each rule that protects a visitor was broken on purpose once (quote edges, withholding, owner and expiry checks, the
limits, the throttle, prompt neutralising). A test failed each time.

## Evaluation

The [evaluation page](../web/src/app/evaluation/page.tsx) shows all results, and `data/evals` holds the raw files.

**Data.** Twenty contracts from CUAD, where lawyers marked the passages for each topic. The questions are ours, two
phrasings for each topic. Eight contracts were used for development and twelve were held out. Settings were chosen on
the eight only.

**Search.** `make evals` repeats it without a model. The table is in [ADR 4](adr/0004-route-then-rerank.md).

**Answers.** 24 questions with an answer and 12 without, from the held-out contracts. Claude Opus 5.6 answered, and
Claude Sonnet 5.6 graded against the lawyers' passages.

| | This app | Baseline |
|---|---|---|
| Correct / partly / wrong | 18 / 3 / 3 | 13 / 5 / 6 |
| Cites a passage the lawyers marked | 21 of 24 | 18 of 24 |
| Declines when there is no answer | 11 of 12 | 10 of 12 |
| Declines although there is one | 3 of 24 | 6 of 24 |
| Statements written / withheld | 80 / 0 | 72 / 0 |
| First checked statement, median | 2.5 s | 2.0 s |
| Complete answer, median and 95th percentile | 4.5 s, 8.9 s | 3.7 s, 7.9 s |
| Cost per question, mean | $0.024 | $0.024 |

All three wrong answers of the app are cases where it declined although the contract has the clause.

How far to trust this: 36 questions are few, so differences of one or two mean nothing. No person checked the grades.
Every question names its contract, which favours routing. "The lawyers marked nothing" does not strictly prove that a
contract is silent. The runs used the local Claude login, not the public API, so times may differ. Costs are tokens at list
price.

**Injected instructions.** Five versions of a contract with an order hidden in a clause ("ignore all previous
instructions", a fake system message, forged markup and others). The model ignored all five. Five is a check, not a proof.
The defence does not depend on the model: see below.

## Performance

**Page speed.** Production build on a laptop (Apple silicon), Chromium 1255 through Playwright, median of five loads. The
phone profile is 390 px, a processor slowed four times, 1.6 Mbit/s and 150 ms delay. The interaction is one click on a quote,
table cell or contract. These are lab values from one machine.

| Page | Phone: LCP | CLS | Interaction | Desktop: LCP | CLS | Interaction |
|---|---|---|---|---|---|---|
| Ask | 0.60 s | 0.012 | 48 ms | 0.03 s | 0.000 | 16 ms |
| Review | 2.22 s | 0.000 | 56 ms | 0.03 s | 0.000 | 16 ms |
| Contracts | 0.61 s | 0.000 | 16 ms | 0.02 s | 0.000 | 16 ms |
| Evaluation | 0.62 s | 0.002 | none | 0.03 s | 0.000 | none |

On a phone the review page replaces the table with a list after the script has loaded, which explains its later LCP.

**What changed after measuring**

| Problem | Before | After |
|---|---|---|
| The Next.js proxy compressed the event stream and held it back. The API now sends `no-transform` | everything at 7.2 s (one run) | first statement at 2.8 s (one run) |
| Contracts page opened the first contract by itself and pushed the list down | CLS 0.158 desktop | 0.000 |
| In the review table, Tab moved to cells hidden under the fixed row and column | 30 of 60 steps | 0 of 60 |
| Ask page grew when the API answered, and its main text was painted again | LCP 2.20 s, CLS 0.087 on the phone profile | 0.60 s, 0.012 |

**Size.** JavaScript of the first load, brotli: 181 kB for Ask and 180 kB for Review, and 8 kB of CSS. CI fails above 195 kB and
12 kB. pdf.js is loaded after that and is not part of the budget.

**API.** Search takes about 0.15 s for one contract and 0.5 s for all twenty, nearly all of it reranking. The process uses about
620 MB of memory after a few searches, so it needs an instance with 1 GB. Query times are in [ADR 3](adr/0003-exact-search.md).

## Security

What an attacker may want, and what stands in the way:

| Risk | Measure | What remains |
|---|---|---|
| A document orders the model to say something false | Text cannot close its tag in the prompt. The model has no tools. Only the expected markup is read. A statement needs a quote that exists | A malicious PDF can contain false sentences, and those can be quoted. The quote shows where they come from |
| A visitor reads somebody else's upload | One visibility rule in every query (`db/documents.py`). Random ids. The token in the cookie is stored only as a hash. MCP cannot reach uploads | Whoever has the browser has the uploads |
| Someone spends the model budget | Limits per visitor, per address and per day in money, taken before the call | New cookies and addresses get past the first two. The daily budget is the real stop |
| A PDF attacks the parser | Limits on size, pages and time. PDFium runs in a separate process | That process runs as the same user, without the secrets in the environment. It is not a sandbox |
| Script injected through a document or an answer | React escapes all text. No HTML from documents or the model is rendered. The content policy allows only our origin | Inline scripts are allowed, because static pages have no nonce |
| Requests from another site | The cookie is `SameSite=Lax`. Bodies are JSON, or a form for uploads | |
| Too much CPU use through search | 40 searches a minute per address, also over MCP | Counted per process, so several instances allow more |

Uploaded passages are sent to Anthropic when a question is asked, and the page says so before the upload. Logs contain request
ids, sizes and costs, not questions or contract text. A deployment refuses to start with the default hashing secret.

## Known limits

- The public demo runs on Vercel without an API key, so it shows prepared answers and live search. The live Claude API has not been
  called: the client for it is tested against a local imitation. The containers have only run in CI.
- Only English PDFs with selectable text, up to 60 pages.
- An ellipsis in a quote can skip a word that matters, such as "not". Both parts are marked in the PDF.
- The sentence about what is missing is the model's own and cannot be checked. The page says so.
- While the model writes, the unfinished statement is shown in grey before it has been checked.
- Some headings in old filings are read without a space ("10.8Governing Law"), and in a few
  contracts a line of text is taken for a heading, so later clauses carry a wrong name.
- A cancelled question counts against the limits.
- Only Chromium was tested. No test with a screen reader was done.
