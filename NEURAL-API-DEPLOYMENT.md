# RUS API deployment

RUS owns the app identity, system instructions, knowledge retrieval, memory context, quotas, and usage accounting. The API sends chat requests to one server-side OpenAI-compatible inference provider. Qwen remains supported; Astral Nexus can be selected without changing the Android app.

## Inference provider settings

For the existing Qwen route, configure these environment variables on the API service:

- `RUS_PROVIDER=qwen`
- `QWEN_BASE_URL`
- `QWEN_MODEL`
- `QWEN_API_KEY`

For Astral Nexus, first create a replacement API key because the previous key was exposed. Then add these environment variables privately in Render:

- `RUS_PROVIDER=astral`
- `ASTRAL_NEXUS_BASE_URL=https://astralgames.ai/v1`
- `ASTRAL_NEXUS_MODEL=gpt-6-astra`
- `ASTRAL_NEXUS_API_KEY` (secret; never commit it or place it in the Android app)

The Astral Nexus gateway uses OpenAI-compatible Chat Completions at `/v1/chat/completions`. RUS uses the selected model's native tool-calling support to propose MCP actions; the Android app still requires the user's approval before executing each tool. The `gpt-6-astra` catalog entry advertises tool support. Check the live model catalog before changing the model ID or assuming another model supports tools.

If you want to return to Qwen, change `RUS_PROVIDER` back to `qwen`. Keep both provider credentials only in the server's secret environment settings.

## Configure Render

1. Open the `rus-neural-api` Web Service in Render.
2. Open **Environment**.
3. Add or update the provider variables above. Use Render's secret-value field for `ASTRAL_NEXUS_API_KEY`; do not put the key in `render.yaml`, GitHub, screenshots, chat, or the APK.
4. Set `RUS_PROVIDER` to `astral` only after the replacement key has been saved.
5. Save changes and let Render deploy the branch containing the API changes.
6. Check `GET /health`. It should report `provider: astral-nexus`, `provider_configured: true`, `mcp_tools_supported: true`, and `ready: true`.

Render's API deployment and the Android APK build are separate. Building the APK does not deploy the API. The APK only needs `RUS_API_URL`; provider keys remain on Render.

## Android build configuration

The Android workflow reads `RUS_API_URL` from the GitHub Actions secret. It does not need the Astral Nexus key. A newly built APK is required to receive frontend changes, but a provider switch on Render does not require a new APK.

## MCP connections

RUS mobile supports MCP Streamable HTTP endpoints and remote relay URLs. Paste an endpoint URL or JSON config in MCP Connections settings.

- Remote MCP endpoints must use HTTPS.
- Plain HTTP is accepted only for localhost, `.local`, or private LAN IPv4 endpoints.
- Optional MCP bearer tokens are stored using Android secure credential storage.
- RUS discovers tools but requires explicit approval before each tool call.
- Desktop `stdio` configurations cannot be launched directly from Android; use a trusted Streamable HTTP bridge or relay.

## Image attachments

The Android composer supports JPEG, PNG, and WebP selection. Image understanding is not automatically enabled by selecting a provider. Configure `ASTRAL_NEXUS_VISION_MODEL` or `QWEN_VISION_MODEL` only when that exact model is confirmed to accept image input on the selected endpoint. The API reports the vision configuration separately.
