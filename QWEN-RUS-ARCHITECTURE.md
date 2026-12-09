# RUS + Qwen architecture

RUS is the product and API. Qwen is only the language-generation engine behind the API.

## Request flow

1. The RUS app sends chat history to the RUS API.
2. RUS authenticates the signed-in Supabase user (or the guest prototype key).
3. RUS retrieves relevant excerpts from its own `data/raw` knowledge files and adds the RUS identity/instructions.
4. RUS calls an OpenAI-compatible Qwen inference server.
5. RUS returns the answer and records prompt/completion usage in RUS's own ledger.

The API identifies itself as `RUS`, not Qwen. Qwen does not own RUS accounts, memory, plans, or token balances.

## Qwen engine connection

The RUS API expects an OpenAI-compatible chat-completions endpoint. Configure these Render environment variables:

- `QWEN_BASE_URL`: base URL ending in `/v1` (the API appends `/chat/completions`).
- `QWEN_MODEL`: exact model name exposed by the inference server; default `Qwen/Qwen3-0.6B`.
- `QWEN_API_KEY`: optional key if the inference server requires one.

The Qwen server must be self-hosted by us. Do not put a hosted Qwen provider URL here if the goal is to avoid that provider's per-request usage. A self-hosted inference server still needs CPU/GPU resources. The current Render free web service is only the RUS gateway and is not sufficient to host a useful Qwen model itself. The inference server can be hosted separately and connected privately or by HTTPS.

## RUS authentication and usage

- Signed-in users send their Supabase access token. The RUS API validates it against Supabase Auth and meters usage under that user's ID.
- Guests use the shared prototype key and share a guest usage bucket.
- Input and output token counts come from the inference server's OpenAI-compatible `usage` response. If it omits usage, RUS estimates counts; estimated counts are marked as usage metrics, not exact tokenizer counts.
- `GET /usage` returns the authenticated account's cumulative input/output tokens and request count.
- Apply `supabase/migrations/20261209000000_rus_usage.sql` to the RUS Supabase project.
- Set `SUPABASE_SERVICE_ROLE_KEY` in Render's secret environment variables. It is a private server secret; never put it in the app or GitHub source.
- Without the migration and service-role key, the API falls back to temporary SQLite accounting. Render's free filesystem is not durable, so that fallback can reset on restarts.

## Important deployment boundary

This code connects RUS to a Qwen-compatible engine; it does not magically provide free compute or deploy the model weights. RUS is not ready to answer through Qwen until `/health` reports `qwen_configured: true` and `ready: true`, and the configured inference server is actually reachable. The RUS Android build also needs its API URL and guest prototype token injected through the existing GitHub Actions secrets. Signed-in users use their own Supabase session token for per-user accounting.
