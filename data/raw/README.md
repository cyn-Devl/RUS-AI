# RUS raw training text

Put UTF-8 `.txt` files in this folder. For every file, add a row to `data/sources.csv` with its exact filename, source, license, and `permission_confirmed=yes` only after verifying that the material is public domain, your own writing, or otherwise explicitly permitted for this use.

The repository includes a conservative optional importer for the Apache-2.0 OpenAssistant OASST1 dataset:

    python -m rus_model.import_oasst1

This downloads the official ready-for-export message file, filters for reviewed English non-synthetic messages, and writes `oasst1_en_filtered.txt`. Read `data/ATTRIBUTION.md` and review the result before training. The repository source manifest includes this optional file; until you run the importer, it is simply skipped by corpus preparation.

Do not add scraped books, copyrighted websites, private conversations, personal records, credentials, or sensitive information without clear permission. Keep source notes so the corpus can be audited. Automated filters are imperfect; inspect imported data before use.

Run `python -m rus_model.prepare_data` from the repository root. It combines approved files, skips unlisted or duplicate files, and checks the minimum size. This verifies provenance fields and basic formatting, not factual quality or model capability.

The project also includes an importer for the Open American National Corpus (OANC):

    python -m rus_model.import_oanc

This downloads the official UTF-8 OANC archive (about 334 MB), verifies its SHA-256 checksum, and writes `oanc_english_open.txt`. It includes both written English and spoken transcripts. The OANC project permits use and redistribution, including commercial development; preserve attribution and read `data/ATTRIBUTION.md`. The dataset is not committed to Git. It is included in corpus preparation after the importer has completed because its filename and permission are recorded in `data/sources.csv`.

## Original conversation curriculum — Set 3

`rus_practical_conversation_curriculum_03.txt` contains original multi-turn examples for vocabulary, grammar, mathematics, science, programming, project planning, corrections, and natural follow-up. It is registered in `data/sources.csv` and is included automatically by corpus preparation.

## Webster's Unabridged Dictionary (historical reference)

Run:

    python -m rus_model.import_websters_dictionary

This downloads Project Gutenberg eBook 29765, removes the Gutenberg header/footer from the training text, and writes bounded reference passages to `websters_unabridged_29765.txt`. The catalog identifies the underlying work as public domain in the USA. It is a historical dictionary, so it should complement—not replace—modern usage references. Review `data/ATTRIBUTION.md` and the generated rights note before redistribution, especially outside the United States.

## Original conversation curriculum — Set 4

`rus_practical_conversation_curriculum_04.txt` adds original multi-turn examples for science, research, programming, privacy, budgeting, teamwork, writing, mathematics, and natural conversational follow-up. It is registered in `data/sources.csv`.

## Everyday conversation curriculum — Set 5

`rus_everyday_conversation_curriculum_05.txt` adds original multi-turn examples for greetings, follow-up questions, clarification, tone adjustment, vocabulary practice, writing help, everyday explanations, and feedback. It is registered in the source manifest and included automatically by corpus preparation.


## English and knowledge curriculum — Set 6

`rus_english_and_knowledge_curriculum_06.txt` adds original paired examples covering grammar in context, natural word usage, phrasal verbs, writing, evidence and reasoning, school-level science and mathematics, geography, computing, and assistant conversation behavior. It is listed in `data/sources.csv` and included by normal corpus preparation.
