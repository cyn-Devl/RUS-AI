# RUS language model

RUS is being developed as an independently trained language model. The model code starts from random weights and does not download pretrained weights or call another AI provider's model API.

## Current model pipeline

- Decoder-only Transformer with causal self-attention.
- Byte-level Byte Pair Encoding (BPE) tokenizer trained from the approved RUS corpus.
- Reproducible initialization using a fixed random seed.
- Separate training and validation portions.
- Gradient clipping and AdamW optimization.
- Periodic validation loss measurement; the best validation checkpoint is saved.
- Top-k, nucleus (top-p), temperature, and repetition-aware sampling.
- Smoke tests for multilingual tokenizer round-tripping, tokenizer save/load, model forward pass, loss, and generation.

The current architecture is intentionally small (128 hidden width, 4 layers, 4 attention heads). It is an engineering prototype, not a capable general-purpose assistant. A successful training job proves that the pipeline ran; it does not prove that generated answers are accurate or useful.

## Data rules

Put UTF-8 text files in data/raw/. Every file must have a matching row in data/sources.csv with its source, license or permission basis, and permission_confirmed=yes.

Use original writing, public-domain material, or material whose exact license permits the intended use. Publicly viewable does not automatically mean reusable. Do not include private conversations, personal records, credentials, or sensitive information. Review the data before training.

Prepare the corpus with:

    python -m rus_model.prepare_data

## Install and test

    python -m pip install -r requirements-model.txt
    python -m rus_model.smoke_test

## Train from scratch

    python -m rus_model.train --steps 500

Training writes:
- checkpoints/rus-small.pt — best validation checkpoint.
- checkpoints/tokenizer.json — tokenizer that must stay paired with that checkpoint.

Generate a sample with:

    python -m rus_model.generate --prompt "User: What is a neural network?\nRUS:"

The manual GitHub Actions workflow runs the smoke test, prepares the permitted corpus, trains on a CPU runner, generates a sample, and uploads the checkpoint, tokenizer, and sample as one artifact. The artifact expires after seven days, so save any version you want to keep.

## Roadmap

1. Expand and review original or properly licensed data.
2. Run repeatable experiments and compare validation loss and sample quality.
3. Add a separate held-out evaluation set and task-specific tests.
4. Improve the model architecture and context length only when the data and compute justify it.
5. Build a secure inference runtime and connect it to the Android interface after model quality is sufficient.

The Android chat screen is currently a UI preview; it is not yet connected to this PyTorch model. The trained checkpoint is not an APK and cannot run in the app by itself. A separate on-device inference integration is still required.
