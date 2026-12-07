# RUS language model

RUS is an independently trained language-model project. Its model weights start from random initialization. The core model does not download pretrained weights or call another AI provider's model API.

## Current model pipeline

- Decoder-only Transformer with causal self-attention, RMSNorm pre-normalization, SwiGLU gated feed-forward blocks, and tied input/output token embeddings.
- Byte-level Byte Pair Encoding (BPE) tokenizer trained from a capped, diverse sample of the RUS training portion only (150,000 bytes by default), keeping tokenizer fitting practical on CPU runners. Token ID 0 is reserved for padding; the 256 raw byte IDs are shifted so a real NUL byte is not confused with padding.
- Reproducible random initialization and deterministic document-section splitting.
- Blank-line-delimited sections are split into training and held-out validation groups before tokenizer training.
- Overlapping next-token windows are built separately inside each conversation/example, including the final tail window, so a training window never joins unrelated examples. Short examples are right-padded with reserved token ID 0 and padding targets are excluded from loss. Held-out examples are kept out of tokenizer fitting and gradient updates.
- AdamW optimization, gradient clipping, learning-rate warmup, and cosine decay.
- Validation is measured over the complete held-out window set at regular intervals; the best validation checkpoint is saved.
- A fixed 48-prompt held-out capability benchmark covers English, reasoning, math, conversation, instruction following, writing, coding/debugging, science, multilingual translation, summarization, structured output, uncertainty, fact-checking, safety, privacy, self-correction, and multi-step planning. Outputs include checkpoint and benchmark hashes for reproducible human review.
- The `rus_model.chat` runtime loads a compatible checkpoint and paired tokenizer, formats multi-turn User/RUS history, generates a response with the neural model, and cuts off at the next role marker. It rejects incompatible checkpoints and mismatched tokenizers.
- Smoke and pipeline tests cover multilingual tokenization, model forward/loss/generation, held-out splitting, train-only tokenizer fitting, checkpoint/tokenizer pairing, and neural chat turn formatting.

The RUS Base prototype uses 256 hidden width, 8 Transformer layers, 8 attention heads, RMSNorm, SwiGLU gated feed-forward blocks, and a 1,024-token context. The architecture is versioned so older checkpoints are not silently mistaken for compatible weights. The development training workflow imports a filtered OASST1 subset before training and defaults to 2,000 CPU training steps. Each run records the actual corpus size, document count, token count, architecture, checkpoint step, and held-out loss. A successful run only proves the pipeline executed; generated answers still require human-reviewed evaluation. A successful training job proves that the pipeline ran; it does not prove that generated answers are accurate or useful.

## Training material

The repository includes original project-authored examples covering:

- Conversation structure, clear explanations, uncertainty, and honest limitations.
- English grammar, sentence construction, paragraphs, essays, editing, and summaries.
- Basic mathematics, science, programming, debugging, and software design.
- Planning, decision-making, project work, creative writing, and game/UI design.
- Privacy, security, source evaluation, and responsible assistant behavior.

These examples are written specifically for this project. They are not copied from a textbook or generated through another model API. The checked-in original raw examples total about 97 KB before tokenization. The manual training workflow downloads and filters English conversations from the Apache-2.0 OpenAssistant OASST1 dataset, then combines the filtered file with the original examples. The resulting corpus size, document count, and token count are measured during each run rather than guessed. Automated filters are imperfect, so the imported data still needs quality review. The checked-in `data/train.txt` is a smaller generated snapshot and is not the complete raw corpus.

## Data rules

Put UTF-8 text files in `data/raw/`. Every file must have a matching row in `data/sources.csv` with its source, license or permission basis, and `permission_confirmed=yes`.

Use original writing, public-domain material, or material whose exact license permits the intended use. Publicly viewable does not automatically mean reusable. Do not include private conversations, personal records, credentials, or sensitive information. Review the data before training.

Prepare the corpus with:

    python -m rus_model.prepare_data

The preparation step checks the source manifest and basic file integrity. It does not independently determine whether a license is valid or whether the writing is high quality.

## Install and test

    python -m pip install -r requirements-model.txt
    python -m rus_model.smoke_test
    python -m rus_model.pipeline_test
    python -m rus_model.chat_test

## Train from scratch

    python -m rus_model.import_oasst1 --min-review-count 2
    python -m rus_model.prepare_data --min-bytes 150000
    python -m rus_model.train --steps 2000 --width 256 --layers 8 --heads 8 --context 1024 --vocab-size 1024 --tokenizer-bytes 150000

Training writes:

- `checkpoints/rus-small.pt` — the best held-out validation checkpoint.
- `checkpoints/tokenizer.json` — the tokenizer that must stay paired with that checkpoint.

The trainer splits blank-line-delimited conversation/example blocks before fitting the tokenizer, keeps validation blocks out of gradient updates, and builds windows within each block (never across unrelated examples). It automatically chooses the longest context supported by training and validation examples, then right-pads shorter examples with a reserved padding token whose target positions are excluded from the loss. This lets short examples contribute without joining unrelated examples; the actual training sequence length is recorded in each checkpoint. It then warms up the learning rate and decays it gradually. The validation loss is useful for comparing experiments, but it is not a direct score for helpfulness or factual accuracy.

## Chat with the neural model

Once a compatible checkpoint and its matching tokenizer exist:

    python -m rus_model.chat

For a single neural response:

    python -m rus_model.chat --once "What can you help me with?"

The chat runner is real neural inference in Python, not the Android preview logic. It carries prior turns in the prompt, preserves the newest context when the context window is full, and stops the displayed answer at the next User/RUS role marker. The current model has no dedicated end-of-turn token, so role-boundary trimming is a practical first step, not a substitute for training a proper stop token.

## Evaluate a checkpoint

    python -m rus_model.evaluate

The evaluation script generates answers to the held-out 48-prompt benchmark and saves JSONL records to `evaluation/rus-benchmark.jsonl`. Each record includes the rubric, checkpoint hash, decoding settings, and blank human-review fields. Run `python -m rus_model.benchmark_test` to verify benchmark coverage. The script deliberately does not assign an automatic intelligence score. Review answers against their rubrics for correctness, clarity, relevance, safety, and instruction following.

The manual GitHub Actions training workflow imports the approved OASST1 subset, prepares the documented corpus, trains from random initialization (2,000 steps by default), generates a response through the neural chat runner, exports ONNX with parity checks, and records benchmark outputs. It must be started deliberately and its outputs reviewed; CI validation does not train a release model or build an APK.

## Roadmap

1. Expand and review original or properly licensed multi-turn assistant conversations; prioritize high-quality assistant answers over raw corpus size.
2. Improve the training objective and response boundaries so RUS learns complete assistant turns rather than only continuing arbitrary text.
3. Run training on the development branch, inspect generated multi-turn conversations, and score the held-out benchmark manually.
4. Add a dedicated end-of-turn token and train the model to stop cleanly.
5. Integrate the verified neural model into Android behind a lazy, failure-safe native runtime boundary. The app must still launch if an optional model runtime is unavailable.
6. Only increase model size and context when corpus size, compute, and evaluation results justify it.

The Android chat screen is currently a UI preview and still uses scripted preview replies. It is not yet connected to this PyTorch model or the ONNX export. The neural chat runner is a separate local Python interface, not an Android feature. The trained checkpoint is not an APK and cannot run in the app by itself.

## Model family plan

The machine-readable target profiles live in `rus_model/tiers.json`. They describe four separately trained RUS-family models:

| Model | Intended plan | Target width / layers | Context target |
|---|---|---:|---:|
| RUS Base | Free | 256 / 8 | 1,024 |
| RUSaric | Pro | 320 / 10 | 1,536 |
| RusSA | Ultra | 448 / 12 | 2,048 |
| BrusRuss | Top tier | 640 / 16 | 3,072 |

These are **architecture targets, not available models**. RUS Base has an experimental architecture, but no capable release checkpoint has been trained or evaluated yet. The other profiles must not be advertised as working AI models until their weights are trained, evaluated, exported, and tested on supported Android devices.

A larger network is not automatically more knowledgeable. Each tier needs enough high-quality, permitted training data, compute, evaluation, and memory/latency testing. The same benchmark prompts should be used for every tier so capability and speed comparisons are meaningful. Subscription access must be verified securely outside the Android client; hiding a model selector is not access control.
