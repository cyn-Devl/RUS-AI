# RUS AI

RUS is an Android assistant project with a custom language model being developed from random initialization.

## Project status

- Android app: bare React Native, built as an Android APK with Gradle in GitHub Actions.
- Language model: experimental 6M+ parameter decoder-only Transformer; capability is not yet established.
- Tokenizer: byte-level BPE trained only on the training split of the approved corpus.
- Neural chat runner: a local Python multi-turn chat loop uses the trained RUS checkpoint directly.
- Android neural inference: not integrated yet.
- External AI model APIs: not used for the core model.

Training now focuses the loss on RUS answer tokens in role-labeled dialogue, while user turns provide context. Each assistant response also receives a learned end-of-turn marker. The Android chat screen still uses a scripted preview bridge; it does not yet call the neural network. The `rus_model.chat` runner is a direct conversation interface to a compatible RUS checkpoint. It formats multi-turn history, generates the next assistant turn, and stops at a trained end-of-turn marker or the next role boundary. This does not mean the current model is already a capable assistant: generated conversations must pass human review, and Android integration remains a separate task.

See [MODEL-READINESS.md](MODEL-READINESS.md) for the v0.0.4 release gate.

## Train and chat with RUS

Open Actions, select Train RUS prototype, choose the `rus/model-quality-gates` branch, and run the workflow. The default is 10,000 training steps. The workflow imports the filtered OpenAssistant corpus, prepares the approved corpus with assistant turn markers, trains from random initialization, runs a one-turn neural sample and a two-turn conversation, verifies ONNX parity, runs the 82-prompt benchmark, applies basic output-quality gates, and uploads the checkpoint, tokenizer, model export, conversation transcripts, and evaluation report.

After downloading the training artifact and placing the checkpoint and tokenizer in the expected paths, start a local conversation with:

    python -m rus_model.chat

Or send one message:

    python -m rus_model.chat --once "What can you help me with?"

The chat runner requires PyTorch and a checkpoint produced by the current RUS architecture. Old checkpoints are rejected rather than silently loaded.

See RUS-MODEL.md for data rules, commands, limitations, and the roadmap.

Only use original writing, public-domain material, or material with a license that permits the intended use. Never add private conversations, personal records, or secrets to the training corpus.

## Get natural English conversation working now

The from-scratch RUS Base is still an experimental 6M+ parameter model and is
not yet capable of reliable general English conversation. More steps on that
small random-initialized model are not a dependable shortcut to language
understanding.

For a useful local conversation baseline, the repository now includes an
optional instruction-model backend. It downloads open model weights and runs
them locally with PyTorch/Transformers; it does not call a hosted chat API.
This is a practical foundation for evaluating RUS's chat experience while the
from-scratch Base remains a separate research track. It is not evidence that
the small from-scratch model has independently learned English.

Install the optional dependencies:

    python -m pip install -r requirements-inference.txt

Start local RUS conversation (first launch downloads the model weights):

    python -m rus_model.pretrained_chat

Send a single message:

    python -m rus_model.pretrained_chat --once "Hey RUS, how are you?"

Run a short multi-turn check:

    python -m rus_model.pretrained_chat --conversation "Hi RUS, how are you?" "I'm learning Python. What should I learn next?"

The default local model is Qwen2.5-0.5B-Instruct. Its weights are downloaded
from Hugging Face and run on the selected local device. A CUDA GPU is strongly
recommended; CPU inference is supported but may be slow. Review the model's
license and usage terms before redistribution. The first download requires
internet access and enough disk space for the model cache.

## Neural message bridge

The Android composer now has a real request path for the RUS neural chat API. It
sends the current conversation turns to `POST /chat`; the Python service calls
`rus_model.chat.RUSChat` with the selected checkpoint and matching tokenizer.
The app continues saving guest chats locally and signed-in chats through
Supabase. If the neural service is not configured or unavailable, the app uses
the clearly labelled offline preview rather than pretending a scripted reply
came from the neural model.

Install the API dependencies with `python -m pip install -r requirements-api.txt`.
Configure `RUS_API_TOKEN` (at least 24 characters), `RUS_CHECKPOINT`, and
`RUS_TOKENIZER`, then run:

    python -m uvicorn rus_model.api:app --host 127.0.0.1 --port 8000

For a development build, set `RUS_API_URL` and `RUS_API_TOKEN` in the app's `.env` file and rebuild the app. GitHub Actions reads these values from repository Actions secrets with the same names.
The API token embedded in a mobile build can be extracted; this shared-token
setup is for private development only, not a public production deployment.
Use an authenticated server-side gateway before exposing the service publicly.
The API refuses to generate if the checkpoint/tokenizer are missing or the
checkpoint has not completed training. A training step is only a readiness
check, not proof of language quality.

The API currently performs full-context recomputation for each generated token.
For a 200M model, CPU response speed may be poor; GPU inference or a KV-cache
runtime optimization may be needed for practical latency. GPU training is still
a separate requirement for learning the corpus.



## Nexus model routing

The Render-hosted RUS API can use an OpenAI-compatible Nexus gateway. Configure these values in the **API service's server environment** (never in the Android app or a public repository):

- `NEXUS_BASE_URL`: the provider's OpenAI-compatible base URL, including its API version path.
- `NEXUS_API_KEY`: the private server-side API key.
- `NEXUS_BACKEND=openai`
- `NEXUS_FAST_MODEL=llm:openai:gpt-6-sol`
- `NEXUS_CODE_MODEL=llm:claude:claude-opus-5`
- `NEXUS_REASONING_MODEL=llm:openai:gpt-6-astra`
- `NEXUS_CREATIVE_MODEL=llm:claude:claude-fable-5`

RUS routes ordinary questions to the fast model, programming/Roblox/Luau scripts to the coding model, Roblox 3D assets/models to the creative model, and architecture or multi-step planning to the reasoning model. The model IDs above are the IDs shown in the user's Nexus model-permissions screenshots; actual availability still depends on the API key's permissions.

To reduce usage, the app sends at most the latest 16 conversation turns, 24 MCP tool descriptions, and 30 saved memory facts. The API uses smaller output budgets for quick replies and larger budgets only for coding or complex tasks. Existing `QWEN_BASE_URL`, `QWEN_API_KEY`, and `QWEN_MODEL` settings remain as a backward-compatible fallback when Nexus is not configured.
