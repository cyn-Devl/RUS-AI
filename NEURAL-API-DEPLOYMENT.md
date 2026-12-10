# RUS Neural API deployment

This container runs the RUS API orchestration service. RUS owns the app identity, system instructions, knowledge retrieval, memory context, quotas, and usage accounting. Text generation is delegated to the OpenAI-compatible inference endpoint configured through `QWEN_BASE_URL` and `QWEN_MODEL`.

## Required model files

The API intentionally starts without a model and reports `neural_ready: false` until both matching files exist:

- `checkpoints/rus-small.pt`
- `checkpoints/tokenizer.json`

These must be a compatible checkpoint/tokenizer pair produced by this repository's current training code. Do not substitute a random checkpoint or a tokenizer from another run.

## Deploy as a container

Build with:

```sh
docker build -f Dockerfile.neural -t rus-neural-api .
```

Run with the checkpoint directory mounted:

```sh
docker run --rm -p 7860:7860 \
  -e RUS_API_TOKEN="replace-with-a-long-random-secret" \
  -v "$PWD/checkpoints:/app/checkpoints:ro" \
  rus-neural-api
```

The server listens on the platform-provided `PORT` (7860 by default).

## Configure the RUS Android build

Set these Android build environment variables:

- `RUS_API_URL`: the HTTPS base URL of the deployed API (no trailing slash).
- `RUS_API_TOKEN`: the same bearer token configured as `RUS_API_TOKEN` on the server.

Add both values as GitHub repository Actions secrets named `RUS_API_URL` and `RUS_API_TOKEN`. The bare React Native Android workflow checks that both are present and injects them into the app bundle with react-native-config. Then build a new APK. An already-installed APK does not receive these settings or code changes.

**Security note:** The API token bundled into the app can be extracted. This bearer token is suitable only for a private prototype with limited access. Before a public release, put user authentication and rate limiting in front of the neural service rather than relying on a shared app-embedded secret.

## Verify before connecting the app

- `GET /health` should return `checkpoint_present: true`, `tokenizer_present: true`, and `neural_ready: true`.
- `POST /chat` requires `Authorization: Bearer <RUS_API_TOKEN>` and a JSON body containing a non-empty `history` whose last role is `user`.

A successful HTTP health check alone is not proof of model quality. Review real generated conversations and the benchmark before calling the model release-ready.


## Image understanding

The Android attachment button can select JPEG, PNG, and WebP images. The API accepts validated image attachments and forwards them using the OpenAI-compatible image content format. Image understanding is **not active** until the connected inference provider supports a vision model.

Set `QWEN_VISION_MODEL` on the API service to the exact vision-capable model identifier available at the same `QWEN_BASE_URL`. Do not set this to a text-only model. The `/health` endpoint reports `vision_configured: true` when the setting is present. If the model provider does not support image input, the API will return a clear error instead of pretending to understand the image.

## Attachments and Roblox project files

The RUS Android composer supports picking images and files. Small text-based files such as `.txt`, `.json`, `.py`, `.lua`, `.luau`, `.html`, `.css`, `.js`, `.ts`, `.xml`, `.rbxmx`, and `.rbxlx` are extracted as text context (with size limits). Binary Roblox model files such as `.rbxm` can be selected, but are not decoded by this text extractor yet. For animation/keyframe assets, use files you own or are authorized to use; RUS can inspect supported XML/text exports and help match the asset to R6/R15 rigs.

## MCP connections

RUS mobile supports MCP Streamable HTTP endpoints and remote relay URLs. Paste an endpoint URL or JSON config in the MCP Connections settings, or send an MCP JSON config directly in chat. Desktop `stdio` configs that require launching a local command are not supported by the Android app; expose those through a trusted Streamable HTTP bridge/relay instead.

- Remote MCP endpoints must use HTTPS.
- Plain HTTP is accepted only for localhost, `.local`, or private LAN IPv4 endpoints (for example, a Rustudio bridge on the same trusted Wi-Fi).
- Optional bearer tokens are stored using Android secure credential storage, not in the JSON config or ordinary chat history.
- RUS discovers tools but requires explicit approval before each tool call. Review the tool arguments before running it.
- A desktop's `localhost` is not the phone's `localhost`. For a local PC/Rustudio bridge, use the PC's LAN IP and ensure both devices are on the same Wi-Fi.


## Deploying the updated API

The Android APK and the RUS API are separate deployments. The APK's GitHub Actions build does not update the Render API service. After the API changes in this branch are merged to the branch watched by Render (normally `main`), confirm Render has deployed the new commit and then check `GET /health` before testing attachments or MCP context. The updated API accepts image attachments and the discovered MCP tool descriptions sent by the app. Image analysis still requires a compatible `QWEN_VISION_MODEL` setting; MCP tools themselves connect directly from the Android app and require per-call approval.
