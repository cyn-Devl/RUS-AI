# RUS model — first experiment

This folder contains a small decoder-only Transformer implemented with PyTorch. Its weights are initialized randomly. It does not download or call a pretrained model, hosted AI service, or third-party model API.

This is a research prototype, not yet a useful conversational assistant. It learns next-byte prediction from a text corpus. A small model trained on a small corpus will produce limited and often incoherent output.

## Prepare training data

Put permitted UTF-8 `.txt` files in `data/raw/`. Document each file in `data/sources.csv`, using `data/sources.csv.example` as a template. The preparation script skips files without a complete permission record and removes exact duplicate files.

```bash
python -m rus_model.prepare_data
```

Review `data/train.txt` before training. Only use your own writing, public-domain text, or material whose license explicitly permits this use. Publicly accessible does not automatically mean reusable.

## Setup

Use Python 3.10+ in an environment with PyTorch installed:

```bash
python -m pip install -r requirements-model.txt
```

## Train

```bash
python -m rus_model.train --steps 5000
```

The default model uses a 128-wide hidden size, 4 Transformer blocks, 4 attention heads, a 256-byte vocabulary, and a 256-token context. Training saves `checkpoints/rus-small.pt`.

## Generate

```bash
python -m rus_model.generate --prompt "Hello, I am RUS."
```

## Roadmap

- Build a tokenizer suited to natural language.
- Prepare a documented, legally usable training corpus.
- Run controlled training experiments and evaluate outputs.
- Improve the model and training pipeline before connecting it to the Android app.

The Android app remains separate from model training. No cloud provider or paid GPU service is required by these starter files.