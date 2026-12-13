# RUS engine stack (0.0.1)

RUS uses three distinct layers. They are not interchangeable, and a configured component is not automatically the active chat engine.

## Rust: MCP protocol core

`native/rus_mcp_core` is the Rust protocol-validation library. It parses JSON-RPC 2.0 messages and Streamable HTTP SSE events, and validates MCP proposals against the selected server and its advertised tool list. The Android build workflow runs its Rust unit tests with the stable Rust toolchain:

```sh
cargo test --manifest-path native/rus_mcp_core/Cargo.toml
```

The mobile client still owns the actual network connection and user approval flow. The Rust crate is a validation core; it is not a standalone MCP server and does not bypass approval.

## PyTorch: RUS model and training

The RUS Transformer is implemented in `rus_model/model.py`, trained with PyTorch, and loaded for local inference by `rus_model/chat.py` through `RUSChat`. Training dependencies are pinned in `requirements-model.txt`; the training workflow installs the CPU PyTorch build and runs model, tokenizer, data, and quality-gate tests.

The neural API container installs CPU PyTorch in `Dockerfile.neural`. A compatible checkpoint and matching tokenizer must be present at:

- `checkpoints/rus-small.pt`
- `checkpoints/tokenizer.json`

A checkpoint is only usable when its architecture and tokenizer hashes match the current code. A successful build does not prove the trained model produces high-quality answers.

## Hosted chat provider

The current `POST /chat` route still uses the configured OpenAI-compatible provider from `QWEN_BASE_URL`, `QWEN_MODEL`, and `QWEN_API_KEY`. PyTorch is used by the model training/local-chat path; it is not silently substituted as the production chat generator. Rust validates MCP protocol data; the app performs the approved tool calls.

## Prompt-budget safety

The API now keeps a smaller estimated prompt budget and caps requested output tokens to reduce the chance of exceeding provider tokens-per-minute limits. Very large MCP results and long conversation histories may still need to be shortened. This is a conservative character-based estimate, not a provider tokenizer.

## Deployment

The Android APK workflow and Render API deployment are separate. Pushing this branch starts configured GitHub Actions workflows; it does not deploy Render unless Render is configured to watch this branch. Check `GET /health` after the API is deployed, then test a short chat and an MCP request separately.
