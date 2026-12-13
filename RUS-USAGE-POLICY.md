# RUS usage tokens and cooldowns

This policy is enforced by the RUS API, not only by the Android interface.

## Signed-in accounts
- Rolling short window: 75 RUS usage tokens per 25 minutes.
- Rolling daily window: 140 RUS usage tokens per 24 hours.
- A normal request reserves 1 token when it starts.
- A long user message reserves 3 tokens when its text is at least 4,000 characters. Change the threshold with `RUS_LARGE_MESSAGE_CHARS`.
- After generation finishes, the request is charged an additional 0.25 token per generation second (capped at 180 seconds for quota accounting).
- A request accepted before a quota boundary is allowed to finish. Its final duration charge is recorded afterward; later requests are blocked if the resulting balance is exhausted.
- If the inference provider fails before a reply is produced, the request reservation is refunded.

## Guest accounts
- The existing 5-request guest allowance is preserved as a rolling 24-hour quota.
- Guest requests use the same 1-token / 3-token long-message and generation-duration accounting.

## Meaning of “RUS token”
These are product usage credits, not the language model's tokenizer tokens or a claim about exact provider billing. Actual provider input/output token usage continues to be measured separately. The credits are a predictable throttle to help manage service costs.

## Storage note
The quota ledger currently uses the API's configured SQLite file (`RUS_USAGE_DB`, default `/tmp/rus-usage.sqlite3`). A production deployment must point this to persistent storage or move the ledger to a durable database; otherwise a redeploy or ephemeral-host restart can reset quota history.

## Extended cooldowns
Random 1–5 day cooldowns are not enabled by default. They need a clearly disclosed probability and policy so users are not unexpectedly locked out. The deterministic 24-hour rolling limit is active instead.
