# RUS 4B research target

## Status

**Planned only — not trained, not a usable model, and not suitable for the current Colab T4 training run.** RUS Base remains the current 6,842,880-parameter experimental checkpoint.

## Proposed configuration

| Setting | Target |
|---|---:|
| Hidden width | 4,096 |
| Transformer layers | 19 |
| Attention heads | 32 |
| Context | 8,192 tokens |
| Vocabulary | 32,768 |
| SwiGLU intermediate width | 10,928 |
| Estimated parameters in this repository's current tied-embedding architecture | 3,995,186,720 |
| FP16 weights alone | about 7.99 GB (7.44 GiB) |

The estimate includes token embeddings, positional embeddings, final RMSNorm, attention projections, SwiGLU projections, and per-layer biases/norms. The output embedding is tied to the input embedding, matching the current implementation.

## Why this is not the next training run

The FP16 weight estimate is only the model weights. Training also needs gradients, optimizer state, activations, temporary attention buffers, and room for the data pipeline. A Colab T4 does not have enough memory to train this configuration from random initialization. Even fitting the weights for inference would leave little practical room on a typical phone.

A rough planning heuristic of 20 training tokens per parameter would put a 4B model near 80 billion training tokens. That is a planning estimate, not a universal rule or a guarantee of quality. The currently reviewed RUS corpus is nowhere near that scale.

## Requirements before attempting it

1. Build a large, diverse, human-reviewed dataset with clear licenses and provenance.
2. Establish a reliable tokenizer and held-out evaluation set before scaling.
3. Secure multi-GPU training hardware and a reproducible distributed-training stack.
4. Train smaller intermediate models and prove conversation quality improves on the same held-out tests.
5. Quantize and benchmark inference on supported Android devices; do not promise on-device 4B performance before real-device tests.
6. Keep the 4B profile marked planned until weights exist and independent evaluation demonstrates capability.

**Rule:** Never change RUS's reported parameter count to 4B unless the checkpoint actually contains approximately 4B trained parameters. A configuration file or architecture target is not a trained model.
