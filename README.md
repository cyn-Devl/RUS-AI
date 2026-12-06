# RUS AI

RUS is an Android assistant project with a custom language model being developed from random initialization.

## Project status

- Android app: Expo / React Native preview.
- Language model: small PyTorch decoder-only Transformer prototype.
- Tokenizer: byte-level BPE trained on the approved project corpus.
- Training: manual GitHub Actions workflow.
- External AI model APIs: not used for the core model.

The app's chat interface is currently a UI preview and is not yet connected to the trained model. The checked-in starter corpus is only about 14.9 KB, so the current neural model is not a generally capable assistant. A successful model-training run is not the same as a production-ready assistant. See [MODEL-READINESS.md](MODEL-READINESS.md) for the v0.0.4 release gate.

## Train RUS

Open Actions, select Train RUS prototype, and choose Run workflow. Start with the default 500 steps. The workflow runs a smoke test, prepares documented training data, trains from random weights, generates a sample, and uploads the checkpoint, tokenizer, and sample as the rus-training-results artifact.

See RUS-MODEL.md for data rules, commands, limitations, and the roadmap.

Only use original writing, public-domain material, or material with a license that permits the intended use. Never add private conversations, personal records, or secrets to the training corpus.
