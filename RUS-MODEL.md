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
- Smoke and pipeline tests cover multilingual tokenization, model forward/loss/generation, held-out splitting, train-only tokenizer fitting, and checkpoint/tokenizer pairing.

The RUS Base prototype uses 256 hidden width, 8 Transformer layers, 8 attention heads, RMSNorm, SwiGLU gated feed-forward blocks, and a 1,024-token context. The architecture is versioned so older checkpoints are not silently mistaken for compatible weights. This increases model sophistication, but does not guarantee better answers without sufficient training data and evaluation. The development training workflow imports a filtered OASST1 subset before training and defaults to 2,000 CPU training steps. Each run records the actual corpus size, document count, token count, architecture, checkpoint step, and held-out loss. A successful run only proves the pipeline executed; generated answers still require human-reviewed evaluation. A successful training job proves that the pipeline ran; it does not prove that generated answers are accurate or useful.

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

## Train from scratch

    python -m rus_model.import_oasst1 --min-review-count 2
    python -m rus_model.prepare_data --min-bytes 100000
    python -m rus_model.train --steps 2000 --width 256 --layers 8 --heads 8 --context 1024 --vocab-size 1024 --tokenizer-bytes 150000

Training writes:

- `checkpoints/rus-small.pt` — the best held-out validation checkpoint.
- `checkpoints/tokenizer.json` — the tokenizer that must stay paired with that checkpoint.

The trainer splits blank-line-delimited conversation/example blocks before fitting the tokenizer, keeps validation blocks out of gradient updates, and builds windows within each block (never across unrelated examples). It automatically chooses the longest context supported by training and validation examples, then right-pads shorter examples with a reserved padding token whose target positions are excluded from the loss. This lets short examples contribute without joining unrelated examples; the actual training sequence length is recorded in each checkpoint. It then warms up the learning rate and decays it gradually. The validation loss is useful for comparing experiments, but it is not a direct score for helpfulness or factual accuracy.

## Evaluate a checkpoint

    python -m rus_model.evaluate

The evaluation script generates answers to the held-out 48-prompt benchmark and saves JSONL records to `evaluation/rus-benchmark.jsonl`. Each record includes the rubric, checkpoint hash, decoding settings, and blank human-review fields. Run `python -m rus_model.benchmark_test` to verify benchmark coverage. The script deliberately does not assign an automatic intelligence score. Review answers against their rubrics for correctness, clarity, relevance, safety, and instruction following.

Generate one custom sample with:

    python -m rus_model.generate --prompt $'User: What is a neural network?\nRUS:'

The manual GitHub Actions training workflow imports the approved OASST1 subset, prepares the documented corpus, trains from random initialization (2,000 steps by default), generates samples, exports ONNX with parity checks, and records benchmark outputs. It must be started deliberately and its outputs reviewed; CI validation does not train a release model or build an APK.

## Roadmap

1. Continue expanding and reviewing original or properly licensed training material.
2. Compare model versions using the same held-out sections and fixed evaluation prompts.
3. Inspect failure cases before changing the data, tokenizer, architecture, or training schedule.
4. Increase model size and context only when data volume and available compute justify the cost.
5. Build a secure on-device inference runtime and connect it to the Android interface after model quality is sufficient.

The Android chat screen is currently a UI preview; it is not yet connected to this PyTorch model. The trained checkpoint is not an APK and cannot run in the app by itself. A separate on-device inference integration is still required.


## Model family plan

The machine-readable target profiles live in `rus_model/tiers.json`. They describe four separately trained RUS-family models:

| Model | Intended plan | Target width / layers | Context target |
|---|---|---:|---:|
| RUS Base | Free | 256 / 8 | 1,024 |
| RUSaric | Pro | 320 / 10 | 1,536 |
| RusSA | Ultra | 448 / 12 | 2,048 |
| BrusRuss | Top tier | 640 / 16 | 3,072 |

These are **architecture targets, not available models**. RUS Base has an expanded experimental architecture, but no capable release checkpoint has been trained or evaluated yet. The other profiles must not be advertised as working AI models until their weights are trained, evaluated, exported, and tested on supported Android devices.

A larger network is not automatically more knowledgeable. Each tier needs enough high-quality, permitted training data, compute, evaluation, and memory/latency testing. The same benchmark prompts should be used for every tier so capability and speed comparisons are meaningful. Subscription access must be verified securely outside the Android client; hiding a model selector is not access control.

## Immediate capability priorities

1. Grow the corpus with original or properly licensed examples across conversation, factual explanation, mathematics, coding, writing, multilingual use, and uncertainty handling.
2. Move from raw next-token examples toward carefully formatted multi-turn assistant conversations while retaining held-out source sections.
3. Add automated data-quality checks for duplicates, malformed turns, empty answers, and train/validation leakage.
4. Evaluate answers for relevance, correctness, instruction following, repetition, and calibration—not validation loss alone.
5. Only increase model size after the corpus and available training compute justify it.
6. Reintroduce Android inference behind a lazy, failure-safe runtime boundary. A missing or incompatible native model must never prevent the chat app from launching.
