# 1. Check quotes on the server

**Status:** accepted

## Context

A model can write a convincing quote that is not in the contract. If the product promises that every
statement can be checked, an invented quote is its worst failure.

## Options

1. Ask for quotes in the prompt and show them as they come.
2. Use the citations feature of the Claude API, which returns the cited text itself.
3. Let the model copy a quote, and compare it with the source.

## Decision

Option 3. The model writes `<statement>` elements with `<quote>` elements inside. The server keeps letters
and digits, ignores spacing, case and punctuation, and looks for the quote in the passages that the model
received (`domain/verification.py`). A quote has to begin and end at a word or number, so "able to
terminate" is not found in "unable to terminate". There is no similarity score. One changed word fails.

Option 2 also guarantees real quotes and needs less code. It was not chosen for three reasons: the rule
would depend on one provider, the local development login does not offer it, and MCP clients need a quote
check that works on text from any model.

## Costs

- The markup, a streaming parser and the matcher are our own code and need their own tests.
- Output tokens are spent on copying quotes.
- The check proves that the words are there, not that the statement follows. As a partial help, numbers in
  a statement that no quote contains are flagged.
- An ellipsis joins two real parts and can hide a "not" between them. The page marks both parts, so the
  gap is visible to the reader.

In the recorded evaluation no statement had to be withheld. The check is a guarantee for the
rare case, not a frequent correction.

## Revisit when

Only one provider will ever be used and the parser becomes a burden, or if withheld statements become
common.
