# RUS AI

RUS is an Android assistant project with a custom language model being developed from random initialization.

## Project status

- Android app: Expo / React Native chat preview.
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
