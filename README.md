# RUS AI

RUS is an Android assistant project with a custom language model being developed from random initialization.

## Project status

- Android app: Expo / React Native preview.
- Language model: 6.84-million-parameter experimental decoder-only Transformer (not yet trained/evaluated as a capable assistant).
- Tokenizer: byte-level BPE trained only on the training split of the approved corpus.
- Training: manual GitHub Actions workflow.
- External AI model APIs: not used for the core model.

The app's chat interface is currently a UI preview and is not yet connected to the neural model. RUS Base has been expanded to 6,842,880 parameters, and the manual training workflow imports a filtered English subset of the Apache-2.0 OpenAssistant OASST1 dataset alongside the original project corpus. The imported corpus size must be measured during training, and the model still needs actual training, human-reviewed evaluation, and Android integration. See [MODEL-READINESS.md](MODEL-READINESS.md) for the v0.0.4 release gate.

## Train RUS

Open Actions, select Train RUS prototype, and choose Run workflow. The default is 1,000 steps. The workflow tests the pipeline, imports and filters OASST1, deduplicates approved examples, prepares the corpus, trains from random initialization, generates a sample, verifies ONNX parity, runs the 48-prompt benchmark, and uploads the checkpoint, tokenizer, model export, and evaluation report as the rus-training-results artifact.

See RUS-MODEL.md for data rules, commands, limitations, and the roadmap.

Only use original writing, public-domain material, or material with a license that permits the intended use. Never add private conversations, personal records, or secrets to the training corpus.
