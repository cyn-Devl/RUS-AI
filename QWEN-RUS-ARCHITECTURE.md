# RUS + Qwen architecture

RUS is the product and API. Qwen is only the language-generation engine behind the API.

## Request flow

1. The RUS app sends chat history to the RUS API.
2. RUS authenticates the signed-in Supabase user (or the guest prototype key).
3. RUS retrieves relevant excerpts from its own `data/raw` knowledge files and adds the RUS identity/instructions.
4. RUS calls a self-hosted, OpenAI-compatible Qwen inference server.
5. RUS returns the answer and records prompt/completion usage in RUS's own ledger.

The API identifies itself as `RUS`, not Qwen. Qwen does not own RUS accounts, memory, plans, or token balances.

## Qwen model host

The repository includes `Dockerfile.qwen`. It runs llama.cpp's OpenAI-compatible server with the official Qwen3-0.6B GGUF Q4_0 model. The model weights are downloaded by llama.cpp when the container starts; they are not sent to a Qwen hosted chatbot/API.

Deploy `Dockerfile.qwen` as a separate container on a machine with enough RAM. Configure the RUS API's Render environment:

- `QWEN_BASE_URL`: the model host's HTTPS base URL ending in `/v1`.
- `QWEN_MODEL`: `Qwen/Qwen3-0.6B`.
- `QWEN_API_KEY`: optional, only if the model host is protected by a bearer key.

The official Qwen GGUF model is Apache-2.0 licensed. The Q4_0 model file is about 429 MB. A model host still needs RAM/CPU to run inference; the current Render free RUS gateway is not sufficient to host the model itself. A self-hosted engine avoids Qwen's per-request API usage, but it does not eliminate compute requirements.

## RUS authentication and usage

- Signed-in users send their Supabase access token. The RUS API validates it against Supabase Auth and meters usage under that user's ID.
- Guests use the shared prototype key and share a guest usage bucket.
- Input and output token counts come from the inference server's OpenAI-compatible `usage` response. If it omits usage, RUS estimates counts.
- `GET /usage` returns the authenticated account's cumulative input/output tokens and request count.
- Apply `supabase/migrations/20261209000000_rus_usage.sql` to the RUS Supabase project.
- Set `SUPABASE_SERVICE_ROLE_KEY` in Render's secret environment variables. It is a private server secret; never put it in the app or GitHub source.
- Without the migration and service-role key, the API falls back to temporary SQLite accounting. Render's free filesystem is not durable, so that fallback can reset on restarts.

## Required app settings

The existing Android workflow still needs these GitHub Actions secrets to produce an APK configured for the RUS API:

- `EXPO_PUBLIC_RUS_API_URL`
- `EXPO_PUBLIC_RUS_API_TOKEN` (guest prototype key; signed-in users use their Supabase session token)

Do not commit API secrets or the Supabase service-role key.

## Readiness

This code connects RUS to a Qwen-compatible engine; it does not provide free compute or deploy model weights by itself. RUS is not ready to answer through Qwen until `/health` reports `qwen_configured: true` and `ready: true`, and a real `/chat` request succeeds.
