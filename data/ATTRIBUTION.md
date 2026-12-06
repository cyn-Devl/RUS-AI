# External training data attribution

## OpenAssistant Conversations Dataset (OASST1)

- Dataset: OpenAssistant/oasst1
- Official dataset card: https://huggingface.co/datasets/OpenAssistant/oasst1
- Source export used by the importer: `2023-04-12_oasst_ready.messages.jsonl.gz`
- License declared by the dataset repository: Apache License 2.0
- Description: human-generated, human-annotated assistant-style conversation messages. The dataset card describes 88,838 messages in the ready-for-export subset.
- Importer: `python -m rus_model.import_oasst1`
- RUS filtering: English only; reviewed and non-deleted messages; non-synthetic messages; minimum review count; conservative exclusion thresholds for spam, language mismatch, PII, inappropriate content, hate speech, sexual content, violence, and toxicity labels.
- Output is not included in Git. The importer writes `data/raw/oasst1_en_filtered.txt`.

The OASST1 source includes multiple conversation branches and user-submitted text. Automated filters are imperfect. Review the imported corpus before training and remove any unsuitable or personal information that remains. Keep this attribution with any redistributed derivative dataset and comply with the Apache-2.0 license terms.

OASST1 is training data only. RUS continues to initialize its own model weights from random values and does not call OpenAssistant or another model API when responding.
