# RUS knowledge and English-data expansion

## Goal

Build a useful English-speaking assistant first, then expand its knowledge responsibly. RUS's core language model remains independently initialized and trained by this project. External datasets provide training examples or reference material; they are not pretrained model weights.

## The four data lanes

1. **Conversation and instruction following (highest priority):** reviewed, licensed English dialogue with multiple turns, clarifying questions, explanations, corrections, summaries, and helpful next steps. Keep full conversation trees together when splitting train/validation.
2. **English foundations:** grammar, spelling, punctuation, vocabulary, word senses, idioms, sentence structure, reading comprehension, and writing at beginner through advanced levels. Prefer carefully edited examples with explanations and varied natural phrasing.
3. **Reference knowledge:** encyclopedia articles, science/history/geography explainers, and dictionary definitions. Preserve article title, author/source, license, revision/date, and section boundaries. Keep factual reference text distinguishable from assistant dialogue.
4. **Audio and spoken English:** podcast transcripts, interviews, lectures, and speech examples only when the transcript/audio is public domain, openly licensed for the intended use, or explicit permission has been obtained. Preserve speaker turns and timestamps when available. Do not scrape ordinary commercial podcast transcripts just because they are publicly readable.

## Candidate source families to review

These are source families with item-level checks. WordNet is now integrated as described below; the others remain discovery leads, not blanket permission to download or train on every item:

- **Project Gutenberg:** public-domain books where the applicable country and edition permit the intended use. Check each item's rights notice; remove boilerplate and retain title/author/source metadata.
- **Princeton WordNet 3.0 and Open English Wordnet 2025:** lexical databases of English word senses, definitions, and usage examples. RUS has checksum-verifying importers for both and converts entries into definition-question examples.
- **Open American National Corpus (OANC):** an open 14.6-million-word American English corpus with over 3.2 million words of spoken transcripts. RUS has a checksum-verifying importer for the official UTF-8 archive; it writes bounded text blocks for language-model training. The OANC project permits use and redistribution, including commercial development, subject to preserving attribution.
- **Wikimedia projects (Wikipedia, Wiktionary, Wikibooks):** content is generally offered under Creative Commons terms that require attribution and may require share-alike distribution. Check the exact project, file, revision, and license; build a complete attribution/ShareAlike plan before importing.
- **Library of Congress / government publications:** many U.S. federal government works are public domain, but third-party material and individual collections can have different rights. Verify item-level rights.
- **Openly licensed educational repositories:** accept only datasets whose exact license allows machine-learning training and the planned redistribution. Record version, URL, license, and access date.
- **Podcasts and audiobooks:** use only creator-authorized, public-domain, or appropriately licensed transcripts/audio. A public RSS feed is not a training license.

Never assume that “free to read,” “available on the internet,” “open access,” or “downloadable” means permission to train or redistribute.

### Specific English reference candidates checked

- **WordNet 3.0 (Princeton):** the official license page says commercial use is permitted if the license notice and disclaimer are preserved on copies and distributions. Keep the complete LICENSE file with any imported data and have an adult/legal reviewer check the intended commercial distribution before release. Official terms: https://wordnet.princeton.edu/license-and-commercial-use
- **Webster's Unabridged Dictionary, Project Gutenberg eBook 29765:** integrated through `rus_model.import_websters_dictionary`. The importer strips Project Gutenberg headers and trademark references from the training text, records the source hash, and keeps a separate rights note. The catalog identifies the underlying work as public domain in the USA. It is an older historical dictionary, not a modern usage authority; check territorial rights before redistribution outside the U.S. Catalog: https://www.gutenberg.org/ebooks/29765
- **Wikimedia text:** do not add until the project has an attribution and share-alike compliance plan for the exact dump and revision.

Princeton WordNet 3.0 and Open English Wordnet 2025 are integrated through `rus_model.import_wordnet` and `rus_model.import_open_english_wordnet`, and both run from the Colab training notebook. The database is downloaded and transformed into `data/raw/wordnet_3_0_en.txt` when the user runs the notebook; it is not committed as a large binary dataset. The original multi-turn dialogue curriculum is committed as `data/raw/rus_everyday_english_dialogues.txt`, `data/raw/rus_practical_conversation_curriculum_03.txt`, and `data/raw/rus_practical_conversation_curriculum_04.txt`, both registered in the source manifest. Neither addition changes existing trained weights until a new training run completes.

## Import and provenance rules

- Put UTF-8 .txt material in data/raw/.
- Add one matching row per file to data/sources.csv with filename,source,license,permission_confirmed.
- Set permission_confirmed=yes only after a human has checked the exact license/permission for the exact material and intended use.
- Keep attribution, license text, source URL, revision/date, and retrieval date in a companion metadata record or source manifest.
- Do not include private chats, personal records, secrets, paywalled content, or scraped commercial transcripts.
- Remove navigation, ads, cookie banners, boilerplate, broken OCR, duplicate passages, and unrelated markup.
- Keep train/validation/test splits grouped by source document or conversation, never by random overlapping chunks.
- Keep held-out evaluation questions and answers out of training data.
- Review a sample from every imported source before training. Automated filters cannot verify factual accuracy or licensing.

The existing `rus_model.prepare_data` command accepts approved UTF-8 text files, deduplicates blank-line-delimited examples, and uses deterministic reservoir sampling with a default 12,000-document cap per source so a single large download cannot overwhelm smaller dialogue and curriculum sources. Set `--max-documents-per-source 0` only when intentionally retaining every unique document. The corpus audit measures size and surface-level quality only; it does not certify factual accuracy, English fluency, or legal rights.

## Training balance

Do not let encyclopedia pages overwhelm conversation examples. For early English-capable RUS experiments, start with a deliberately balanced mix, then tune it using held-out evaluations:

- 45% high-quality assistant conversations and instruction following
- 25% English language learning and writing examples
- 20% factual reference text and question-answer examples with verified answers
- 10% reasoning, math, coding, safety, and general helpfulness

These are initial experiment weights, not a universal optimum. Track the actual token mix, not just file counts. The current deterministic 12,000-document-per-source cap prevents a single large file from dominating, but it does not yet enforce these exact category percentages. Avoid repeating small datasets to make the corpus appear larger.

## Important product architecture

Training helps RUS learn language patterns and general knowledge, but an encyclopedia or dictionary that must be current and verifiable should also be available through a separate retrieval system. The planned knowledge layer should:

1. index approved source passages with title, source, license, and revision metadata;
2. retrieve relevant passages for a user's question;
3. pass only relevant excerpts to RUS within its context window;
4. show source attribution and distinguish retrieved facts from model-generated explanation;
5. say when no reliable passage was found instead of inventing a citation.

This retrieval layer is not a substitute for a capable language model. RUS still needs strong conversation training and human-reviewed evaluation.

## Milestones

- **English foundations:** demonstrate clear grammar explanations, definitions, paraphrasing, spelling corrections, and multi-turn tutoring.
- **Conversation readiness:** pass varied multi-turn tasks, retain context, ask clarifying questions, and recover gracefully from corrections.
- **Knowledge grounding:** answer from retrieved encyclopedia/dictionary passages and cite the source correctly.
- **Spoken-English expansion:** add only authorized transcripts; evaluate speaker-turn handling, punctuation, disfluencies, and summarization.
- **Scale-up:** increase model size only after data quality, token volume, compute, and quality gains justify it. The 4B profile remains a research target until an actual checkpoint is trained and evaluated.

## Acceptance tests for every new data batch

- Provenance and exact license reviewed.
- No private or sensitive data.
- English-language and text-integrity checks pass.
- Duplicates and boilerplate measured.
- Factual spot-checks completed for reference material.
- Train/validation/test leakage check passes.
- Held-out English and multi-turn benchmarks do not regress.
- Actual generated conversations are reviewed by a human.

## OANC spoken and written English

The OANC importer is `rus_model.import_oanc`. It downloads the 334 MB UTF-8 XML archive, verifies the official release checksum, extracts primary text without unpacking the archive, and writes `data/raw/oanc_english_open.txt`. The corpus contains both written genres and spoken American English transcripts (including telephone and face-to-face conversations). It provides broad examples of real English usage, but it is not a substitute for assistant-style dialogue data. Keep OANC text distinct from RUS-authored conversations and preserve the source attribution. The importer is included in the CI test suite; the full corpus download is deliberately not performed in CI.


## Open English Wordnet 2025

The Open English Wordnet 2025 release is available under CC BY 4.0. Its XML includes lexical entries, senses, definitions, and usage examples. RUS downloads the official 2025 XML gzip archive, verifies its SHA-256, and converts usable lemma/synset pairs into short definition questions. Run `python -m rus_model.import_open_english_wordnet`. The output is `data/raw/open_english_wordnet_2025.txt`; attribution is written to `data/licenses/OPEN-ENGLISH-WORDNET-2025-ATTRIBUTION.txt`. This adds word meaning and example usage, not pretrained neural weights.


## Webster dictionary and conversation curriculum Set 4

The Colab import cell now runs `rus_model.import_websters_dictionary`, which downloads the Project Gutenberg eBook 29765 plain-text edition over HTTPS, checks the expected Gutenberg body markers, removes the Gutenberg wrapper, and creates bounded dictionary passages. The catalog identifies the underlying historical work as public domain in the USA. The separate generated rights notice records the source URL and downloaded SHA-256. This is not a modern usage dictionary; use it alongside the WordNet resources and original usage examples.

The fourth original conversation curriculum adds multi-turn question/answer examples covering science, research, source evaluation, programming, APIs, databases, privacy, budgeting, teamwork, writing, mathematics, and how an assistant should handle ambiguity, feedback, and uncertainty. It is committed as `data/raw/rus_practical_conversation_curriculum_04.txt` and registered in the source manifest.


## Everyday conversation curriculum Set 5

The fifth original dialogue set focuses specifically on the back-and-forth behavior RUS needs: responding to greetings, asking relevant follow-ups, noticing ambiguity, accepting corrections without blindly agreeing, changing answer length when asked, and maintaining context across multiple turns. It also includes ordinary questions about school subjects, programming, writing, research, and daily planning. The file is `data/raw/rus_everyday_conversation_curriculum_05.txt`.


## English and knowledge curriculum — Set 6

Set 6 is original project-authored paired dialogue. It broadens grammar in context, natural word usage, phrasal verbs, reading and writing, evidence evaluation, scientific reasoning, mathematics, geography, computing concepts, and assistant behaviors such as uncertainty, correction, clarification, and context tracking. It is registered in `data/sources.csv` and eligible for normal corpus preparation. Inclusion does not itself prove the model has learned it.
