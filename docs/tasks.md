# Tasks

The work as technical tasks. Status is `Done`, `Partly done` or `Not done`.

## Backend

**B1. Read a PDF into words with positions.** Done
- A quote found in the text can be marked in the document to the word.
- A scan, a locked file, a file that is no PDF and a file that is too long each give their own message.
- A crash or hang of the parser does not stop the service.
- *Verified:* tests with generated PDFs. Highlights compared with the text layer in the browser test.

**B2. Split contracts along their clauses.** Partly done
- Passages follow clause numbers, cover the text without gaps and fit the embedding model.
- *Verified:* unit tests, and the outlines of all 20 contracts read by eye.
- *Open:* in a few contracts (Bluefly, Calm, Premier) a line of text is taken for a heading, and the clauses after it get its name.

**B3. Search, measured against labels by lawyers.** Done
- Every step can be switched off, so its value can be measured.
- Settings are chosen on development contracts and reported on held-out ones.
- *Verified:* `make evals`, results in [ADR 4](adr/0004-route-then-rerank.md).

**B4. Answers with quotes checked while they stream.** Done
- A statement without a real quote never reaches the answer.
- Each statement arrives as soon as it is checked.
- *Verified:* tests with a scripted model that invents quotes. Live runs in the browser.

**B5. Treat documents as hostile input.** Done
- Orders inside a contract change nothing.
- *Verified:* a test in which the model obeys the order and the server still withholds the result. Five attacks against the real model.

**B6. Private uploads that expire.** Done
- No other visitor, and no MCP client, can read an upload. It is gone after 24 hours.
- *Verified:* tests with two visitors and with an expired upload.

**B7. Control the cost.** Done
- Limits hold under parallel requests. A failed model call gives the question back.
- *Verified:* 20 parallel requests against a limit of 4.

**B8. MCP server.** Done
- Search, read and check quotes over stdio and HTTP.
- *Verified:* tests with the official MCP client.

**B9. Containers and CI.** Partly done
- *Verified:* the commands of the workflow were run locally.
- *Open:* the workflow has not run on GitHub, and the images have not been built.

**B10. Limits shared by several instances.** Not done
- The search throttle counts per process. One instance is enough for a demo.

## Frontend

**F1. An answer beside its source.** Done
- A click on a statement opens the right page with the quoted words marked, at any width.
- *Verified:* the browser test compares the marked area with the text under it, at 1440 px and 390 px.

**F2. Streaming that can be stopped.** Done
- Stop ends the model call and keeps the checked statements. A late event of an old question is ignored.
- *Verified:* reducer tests, browser test, and the API log of a stopped live run.

**F3. Every view has an address.** Done
- Answer, quote, table cell and clause can be shared, and Back works.
- *Verified:* in the browser. Unit tests for reading the address.

**F4. Review table with decisions.** Done
- Decisions appear at once and are taken back if saving fails. A change from another tab is noticed, not overwritten.
- *Verified:* the same cell changed in two tabs. The second change is refused and the first one shown.

**F5. Useful without the API.** Done
- Recorded answers, table and evaluation work with the API down. What does not work says why.
- *Verified:* in the browser with the API stopped.

**F6. Speed budget.** Done
- First-load JavaScript below 195 kB, layout shift below 0.1, LCP below 2.5 s on the phone profile.
- *Verified:* `npm run size` and the measurements in [quality.md](quality.md).

**F7. Keyboard and screen readers.** Partly done
- *Verified:* main flow by keyboard, visible focus, reduced motion, names and states of the controls.
- *Open:* no test with a real screen reader.
