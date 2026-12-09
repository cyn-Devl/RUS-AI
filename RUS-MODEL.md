# RUS language model

RUS is an independently trained language-model project. Its model weights start from random initialization. The core model does not download pretrained weights or call another AI provider's model API.

## Current model pipeline

- Decoder-only Transformer with causal self-attention, RMSNorm pre-normalization, SwiGLU gated feed-forward blocks, and tied input/output token embeddings.
- Byte-level Byte Pair Encoding (BPE) tokenizer trained from a capped, diverse sample of the RUS training portion only (150,000 bytes by default). Token ID 0 is reserved for padding.
- Reproducible random initialization and deterministic document-section splitting.
- Blank-line-delimited examples are split into training and held-out validation groups before tokenizer training.
- Overlapping next-token windows are built separately inside each conversation/example; windows never cross unrelated examples.
- Corpus preparation adds a repeated `<|end_of_turn|>` marker after each complete RUS assistant turn. The model can learn when a reply should stop, rather than relying only on an arbitrary token limit.
- Training masks out User prompt tokens for role-labeled dialogues and computes loss on RUS assistant response tokens only. Unlabeled educational and writing examples remain fully trained. This directs the model's learning toward producing answers rather than imitating the user's side of a conversation.
- AdamW optimization, gradient clipping, learning-rate warmup, and cosine decay.
- Validation is measured over held-out windows; the best validation checkpoint is saved.
- A fixed 82-prompt held-out benchmark covers English, reasoning, math, conversation, instruction following, writing, coding/debugging, science, multilingual translation, summarization, structured output, uncertainty, fact-checking, safety, privacy, self-correction, and multi-step planning.
- The `rus_model.chat` runtime loads a compatible checkpoint and paired tokenizer, formats multi-turn User/RUS history, generates the next response with the neural model, and stops at the trained end-of-turn marker or the next role marker.
- Tests cover model mechanics, data preparation, conversation formatting, and response boundaries.

The RUS Base prototype uses 256 hidden width, 8 Transformer layers, 8 attention heads, RMSNorm, SwiGLU, and a 1,024-token context. This architecture does not guarantee useful answers without sufficient training and evaluation. The workflow defaults to 10,000 CPU training steps. Each run records corpus size, document/token counts, architecture, checkpoint step, and held-out loss. Training completion alone is not evidence of assistant capability.

## Training material

The project includes original examples for conversation, explanations, English writing, mathematics, science, programming, debugging, planning, privacy, and responsible AI. The Colab workflow now also generates 98 original English-foundation dialogue examples from 49 curated lessons covering parts of speech, sentence structure, agreement, punctuation, common word confusions, vocabulary, reading comprehension, writing clarity, summaries, and conversation skills. Run `python -m rus_model.import_english_foundations` to create `data/raw/rus_english_foundations.txt` and register it in the source manifest. The workflow imports Princeton WordNet 3.0 lexical definitions and a filtered English subset of Apache-2.0 OpenAssistant OASST1. WordNet's license notice is retained. These sources add vocabulary and reference material, but they do not by themselves prove language understanding. Actual corpus size and counts are measured during each run. Automated filtering is imperfect; review data before training.

## Data rules

Put UTF-8 text files in `data/raw/`. Every file needs a matching row in `data/sources.csv` with source, license or permission basis, and `permission_confirmed=yes`. Use original writing, public-domain material, or material whose exact license permits the intended use. Never include private conversations, personal records, credentials, or sensitive information.

Prepare the corpus:

    python -m rus_model.prepare_data

Preparation checks source provenance and basic formatting. It does not independently determine license validity or writing quality.

## Install and test

    python -m pip install -r requirements-model.txt
    python -m rus_model.smoke_test
    python -m rus_model.pipeline_test
    python -m rus_model.chat_test
    python -m rus_model.session_store_test
    python -m rus_model.import_english_foundations_test

## Larger from-scratch experiment

The trainer supports an experimental `--profile rusaric` scale-up: width 320,
10 Transformer layers, 10 attention heads, 2,048 vocabulary entries, and a
1,536-token model context. It is initialized from random weights and is not a
pretrained model. It writes to `checkpoints/rusaric.pt` and
`checkpoints/tokenizer-rusaric.json` by default, preserving the Base files.
Do not point it at the Base checkpoint. This profile needs substantially more
approved conversational data and GPU compute; increasing parameter count by
itself does not create English understanding.

The BPE encoder uses a ranked merge heap and linked token positions to avoid
repeated full-sequence scans. A regression test compares its output against
the original merge algorithm to ensure token IDs and merge order stay the same.

## Train from scratch

    python -m rus_model.import_oasst1 --min-review-count 2
    python -m rus_model.import_wordnet --max-examples 100000
    python -m rus_model.import_english_foundations
    python -m rus_model.prepare_data --min-bytes 150000
    python -m rus_model.train --steps 10000 --width 256 --layers 8 --heads 8 --context 1024 --vocab-size 1024 --tokenizer-bytes 150000

Training writes `checkpoints/rus-small.pt` and its paired `checkpoints/tokenizer.json`. The corpus is split by whole examples before tokenizer fitting. Training windows never cross example boundaries. For role-labeled dialogue, only RUS response tokens contribute to the training loss; user messages remain context, not prediction targets. The trainer uses a held-out validation split and records hashes and counts. Validation loss is useful for comparing experiments, but it is not a direct score for helpfulness or factual accuracy.

## Chat with the neural model

Once a compatible checkpoint and tokenizer exist:

    python -m rus_model.chat

Or send one message:

    python -m rus_model.chat --once "What can you help me with?"

This is actual neural inference in Python, not the Android preview logic. Interactive sessions automatically save and reload their full message history in `sessions/default.json`; use `--session-file path/to/chat.json` to select another local file, and type `/reset` to clear that session. The file stays on the machine running the Python process unless the user copies it elsewhere. The prompt still has a finite model context window, so only the most recent turns fit into each generated prompt. RUS carries those turns in the prompt and stops when the model emits `<|end_of_turn|>`, with role-boundary trimming as a fallback. A checkpoint trained before the end-of-turn data change will not have learned that marker reliably, so retrain after updating the corpus pipeline.

## Evaluate a checkpoint

    python -m rus_model.evaluate

The evaluator writes the 82-prompt benchmark to `evaluation/rus-benchmark.jsonl`. Human-review fields remain blank until a person scores correctness, clarity, relevance, safety, and instruction following. No automatic intelligence score is fabricated.

The manual training workflow imports the approved OASST1 subset, prepares the corpus with assistant turn markers, trains from random initialization, generates a one-turn neural sample and a two-turn follow-up conversation, applies readability and limited relevance/factual gates, exports ONNX with parity checks, and records benchmark outputs. It must be started deliberately and its artifacts reviewed. CI validation does not train a release model or build an APK.

## Roadmap

1. Expand and review high-quality, licensed multi-turn assistant conversations; prioritize helpful answer quality over raw corpus size.
2. Run training on the development branch and inspect actual multi-turn conversations and benchmark outputs.
3. Improve data and training based on observed failures; compare models on the same held-out prompts.
4. Integrate the verified model into Android behind a lazy, failure-safe native runtime. The app must still launch if the optional native runtime is unavailable.
5. Test the integrated app on a real Android phone before any release.
6. Increase model size only when data, compute, and evaluation justify it.

The Android chat screen is still a scripted preview and is not connected to the PyTorch model or ONNX export. The neural chat runner is a separate local Python interface, not an Android feature. A trained checkpoint is not an APK.

## 4B research target\n\nThe proposed 3,995,186,720-parameter configuration and its compute/data requirements are documented in [RUS-4B-RESEARCH-PLAN.md](RUS-4B-RESEARCH-PLAN.md). It is a research target only, not a trained tier or a configuration that can run on the current Colab setup.\n\n## Model family plan

The machine-readable target profiles live in `rus_model/tiers.json`. They describe four separately trained models:

| Model | Intended plan | Target width / layers | Context target |
|---|---|---:|---:|
| RUS Base | Free | 256 / 8 | 1,024 |
| RUSaric | Pro | 320 / 10 | 1,536 |
| RusSA | Ultra | 448 / 12 | 2,048 |
| BrusRuss | Top tier | 640 / 16 | 3,072 |

These are architecture targets, not available models. No tier should be advertised as a working AI until its weights are trained, evaluated, exported, and tested on supported Android devices.


## English and knowledge expansion

The data expansion policy, source families to review, licensing rules, proposed data balance, podcast-transcript restrictions, and retrieval-grounding roadmap are documented in [DATA-KNOWLEDGE-EXPANSION.md](DATA-KNOWLEDGE-EXPANSION.md). This is a collection and review plan, not a claim that encyclopedia, dictionary, or podcast datasets have already been downloaded or trained into RUS. A future knowledge retrieval layer is needed for verifiable and updateable reference answers.
