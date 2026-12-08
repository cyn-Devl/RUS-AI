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

## Princeton WordNet 3.0

- Dataset: Princeton WordNet 3.0 lexical database
- Official license and commercial-use terms: https://wordnet.princeton.edu/license-and-commercial-use
- Official database download: https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz
- Copyright notice: WordNet 3.0 Copyright 2006 by Princeton University. All rights reserved.
- Importer: `python -m rus_model.import_wordnet`
- Output: `data/raw/wordnet_3_0_en.txt`
- The importer writes the WordNet license notice text bundled in `rus_model/import_wordnet.py` to `data/licenses/WORDNET-3.0-LICENSE-NOTICE.txt`; it does not currently extract the upstream license file from the archive. Compare the notice against the official current license and preserve all required notices and disclaimers before redistribution or commercial use. Do not use Princeton's name in advertising or publicity.
- The generated examples turn lexical synsets and glosses into short definition questions. WordNet is lexical reference data; it does not provide broad encyclopedic coverage or replace high-quality dialogue training.

Review the generated output and license file before training or distributing a model or dataset.

## Open American National Corpus (OANC)

- Dataset: Open American National Corpus, UTF-8 XML release 1.0.1.
- Official project description and license: https://anc.org/OANC/
- Project states that the OANC is freely available for research and development, including commercial development, and is unrestricted in use and redistribution.
- Download archive: `OANC-1.0.1-UTF8.zip`, published in the ANC project's dataset release archive.
- SHA-256: `1a5c37b0227c176d2c5a00f23721e70e7489782e31ba14e58e47f56eff04d24f`.
- Importer: `python -m rus_model.import_oanc`.
- Output: `data/raw/oanc_english_open.txt`; generated locally and not committed to Git.
- Contents: contemporary American English across spoken and written genres, including telephone and face-to-face speech transcripts. The official OANC page reports approximately 14.6 million words, including more than 3.2 million spoken words.
- The importer verifies the archive checksum, extracts text without unpacking untrusted paths, and creates bounded training blocks. Review the generated text and preserve this attribution with redistributed derivatives.

## Open English Wordnet 2025

- Dataset: Open English Wordnet 2025, Global Wordnet Association community.
- Official project and release: https://github.com/globalwordnet/english-wordnet/releases/tag/2025-edition
- Official license: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/
- Archive: `english-wordnet-2025.xml.gz`.
- SHA-256: `9ca6d1dcb75f822fdd66617f7d9da48142ace38dd544d6ad5e2feca1674ad3fe`.
- Importer: `python -m rus_model.import_open_english_wordnet`.
- Output: `data/raw/open_english_wordnet_2025.txt`; generated locally and not committed to Git.
- Transformation: lexical entries and synset definitions are converted into short definition questions; the first available usage example is included when present.
- Attribution: Open English Wordnet 2025, Global Wordnet Association community, https://github.com/globalwordnet/english-wordnet, CC BY 4.0. The importer writes an attribution notice to `data/licenses/OPEN-ENGLISH-WORDNET-2025-ATTRIBUTION.txt`.

The importer verifies the official release SHA-256 before parsing. These definitions expand word senses and usage examples, but they are not a replacement for natural dialogue or factual encyclopedic material.


## Webster's Unabridged Dictionary — Project Gutenberg eBook 29765

- Catalog: https://www.gutenberg.org/ebooks/29765
- Text URL: https://www.gutenberg.org/ebooks/29765.txt.utf-8
- The current catalog identifies the underlying work as public domain in the United States; the book is a late-19th-century historical dictionary.
- Rights explanation: https://www.gutenberg.org/policy/license.html
- Importer: `python -m rus_model.import_websters_dictionary`.
- Output: `data/raw/websters_unabridged_29765.txt`; generated locally and not committed to Git.
- The importer strips the Project Gutenberg header, footer, and trademark references from the training text, while retaining a separate source/rights note in `data/licenses/WEBSTERS-29765-RIGHTS.txt`.
- The importer prints and records the downloaded file's SHA-256 for provenance. It does not claim the historical dictionary is a modern usage authority.
- Rights are recorded as U.S.-public-domain only. Check the relevant country's law before redistribution outside the USA.
