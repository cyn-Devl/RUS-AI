# RUS training data

The model learns from text examples. The quality, diversity, and legal permissions of the corpus matter more than simply collecting a huge number of files.

1. Add UTF-8 `.txt` files to `data/raw/`.
2. Copy `data/sources.csv.example` to `data/sources.csv` and record each file's source and license.
3. Set `permission_confirmed` to `yes` only when you have verified that the material is your own, public domain, or otherwise explicitly licensed for this use.
4. Run `python -m rus_model.prepare_data` to create `data/train.txt`.
5. Review the prepared corpus before training.

Do not include private messages, personal records, passwords, or other sensitive information. Do not assume that publicly viewable text is free to use for model training.

The first tokenizer converts UTF-8 bytes directly into token IDs. A dedicated tokenizer can be built later.
