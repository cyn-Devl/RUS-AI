# Raw training text

Put UTF-8 `.txt` files in this folder. For every file, add a row to `data/sources.csv` with its exact filename, source, license, and `permission_confirmed=yes` only after verifying that the material is public domain, your own writing, or otherwise explicitly permitted for this use.

Do not add scraped books, copyrighted websites, private conversations, personal records, or sensitive information without clear permission. Keep source notes so the corpus can be audited.

Run `python -m rus_model.prepare_data` from the repository root. It combines approved files into `data/train.txt`, skips unlisted or duplicate files, and checks that the corpus is large enough for the preparation step.
