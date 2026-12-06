# RUS raw training text

Put UTF-8 `.txt` files in this folder. For every file, add a row to `data/sources.csv` with its exact filename, source, license, and `permission_confirmed=yes` only after verifying that the material is public domain, your own writing, or otherwise explicitly permitted for this use.

The repository includes a conservative optional importer for the Apache-2.0 OpenAssistant OASST1 dataset:

    python -m rus_model.import_oasst1

This downloads the official ready-for-export message file, filters for reviewed English non-synthetic messages, and writes `oasst1_en_filtered.txt`. Read `data/ATTRIBUTION.md` and review the result before training. The repository source manifest includes this optional file; until you run the importer, it is simply skipped by corpus preparation.

Do not add scraped books, copyrighted websites, private conversations, personal records, credentials, or sensitive information without clear permission. Keep source notes so the corpus can be audited. Automated filters are imperfect; inspect imported data before use.

Run `python -m rus_model.prepare_data` from the repository root. It combines approved files, skips unlisted or duplicate files, and checks the minimum size. This verifies provenance fields and basic formatting, not factual quality or model capability.
