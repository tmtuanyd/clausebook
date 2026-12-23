# 5. Recorded answers for a public demo

**Status:** accepted

## Context

The app is public and has no sign-up. Every new answer costs money, and a small API host may be asleep when a visitor
arrives.

## Options

1. Always call the model.
2. Canned examples written by hand.
3. Real answers, recorded once and labelled as recordings.

## Decision

Option 3, and option 1 on top if a key is configured. `api/evals/recording.py` runs the prepared questions through the
normal service and stores the answers with model, date, time and cost. The web build includes them, so the first page
is static and complete. The page names the model and says that the answer was recorded.

Without a key, a new question runs the search and shows passages. With a key, limits apply per visitor, per address
and per day in money. They are taken before the model is called, in one SQL statement each, so parallel requests
cannot pass them.

## Costs

- Recordings age. After a change to the prompt, the model or the splitter they must be made again. Once, only the clause
  names in them were recomputed by script after a fix to the naming. Text, quotes and positions were left as recorded.
- Two ways to show an answer have to stay the same. Both use one `Answer` type and one component.
- A cancelled question keeps its reserved cost, so the daily budget errs on the strict side.

## Revisit when

Visitors sign in. Limits per account would then be fairer than limits per cookie and address.
