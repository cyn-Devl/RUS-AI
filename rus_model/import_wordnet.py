"""Import Princeton WordNet 3.0 lexical definitions into RUS training examples.

The importer writes the WordNet license notice text bundled with this project.
Review the official license before redistribution or commercial use.
"""
import argparse
import re
import tarfile
import urllib.request
from pathlib import Path

SOURCE_URL = "https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz"
LICENSE_URL = "https://wordnet.princeton.edu/license-and-commercial-use"
USER_AGENT = "RUS-AI-WordNet-Importer/1.0"
DATA_FILES = ("data.noun", "data.verb", "data.adj", "data.adv")
LICENSE_NOTICE = """WordNet Release 3.0

This software and database is being provided to you, the LICENSEE, by Princeton University under the following license. By obtaining, using and/or copying this software and database, you agree that you have read, understood, and will comply with these terms and conditions.

Permission to use, copy, modify and distribute this software and database and its documentation for any purpose and without fee or royalty is hereby granted, provided that you agree to comply with the following copyright notice and statements, including the disclaimer, and that the same appear on ALL copies of the software, database and documentation, including modifications that you make for internal use or for distribution.

WordNet 3.0 Copyright 2006 by Princeton University. All rights reserved.

THIS SOFTWARE AND DATABASE IS PROVIDED "AS IS" AND PRINCETON UNIVERSITY MAKES NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR IMPLIED. BY WAY OF EXAMPLE, BUT NOT LIMITATION, PRINCETON UNIVERSITY MAKES NO REPRESENTATIONS OF MERCHANTABILITY OR FITNESS FOR ANY PARTICULAR PURPOSE OR THAT THE USE OF THE LICENSED SOFTWARE, DATABASE OR DOCUMENTATION WILL NOT INFRINGE ANY THIRD PARTY PATENTS, COPYRIGHTS, TRADEMARKS OR OTHER RIGHTS.

The name of Princeton University or Princeton may not be used in advertising or publicity pertaining to distribution of the software and/or database. Title to copyright in the software, database and associated documentation shall at all times remain with Princeton University and LICENSEE agrees to preserve same.

Official license: https://wordnet.princeton.edu/license-and-commercial-use
"""


def parse_data_line(line):
    """Return lemma list and gloss from one WordNet data line."""
    line = line.strip()
    if not line or line.startswith(" ") or line.startswith("\t") or "|" not in line:
        return None
    left, gloss = line.split("|", 1)
    fields = left.split()
    if len(fields) < 5:
        return None
    try:
        word_count = int(fields[3], 16)
    except ValueError:
        return None
    cursor = 4
    lemmas = []
    for _ in range(word_count):
        if cursor + 1 >= len(fields):
            return None
        lemma = fields[cursor].replace("_", " ").strip()
        cursor += 2  # lemma and lexical id
        if lemma:
            lemmas.append(lemma)
    gloss = gloss.strip()
    if not lemmas or not gloss:
        return None
    # WordNet examples are quoted after the definition; keep the full gloss.
    gloss = re.sub(r"\s+", " ", gloss)
    return lemmas, gloss


def iter_examples(root, max_examples):
    count = 0
    seen = set()
    for filename in DATA_FILES:
        matches = list(root.rglob(filename))
        if not matches:
            raise SystemExit(f"WordNet archive is missing {filename}.")
        with matches[0].open("r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                parsed = parse_data_line(line)
                if not parsed:
                    continue
                lemmas, gloss = parsed
                # Use the most readable lemma for a synset; avoid noisy identifiers.
                lemma = next(
                    (word for word in lemmas if re.fullmatch(r"[A-Za-z][A-Za-z -]{1,48}", word)),
                    None,
                )
                if not lemma:
                    continue
                key = (lemma.casefold(), gloss.casefold())
                if key in seen:
                    continue
                seen.add(key)
                answer = f"One meaning of {lemma!r} is: {gloss}"
                yield f"User: What does {lemma} mean?\nRUS: {answer} <|end_of_turn|>"
                count += 1
                if count >= max_examples:
                    return


def main():
    parser = argparse.ArgumentParser(description="Import licensed Princeton WordNet 3.0 definitions.")
    parser.add_argument("--output", default="data/raw/wordnet_3_0_en.txt")
    parser.add_argument("--cache", default="data/cache/WNdb-3.0.tar.gz")
    parser.add_argument("--license-output", default="data/licenses/WORDNET-3.0-LICENSE-NOTICE.txt")
    parser.add_argument("--max-examples", type=int, default=100000)
    parser.add_argument("--source-url", default=SOURCE_URL)
    args = parser.parse_args()
    if args.max_examples < 100:
        raise SystemExit("--max-examples must be at least 100.")

    cache = Path(args.cache)
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.is_file():
        request = urllib.request.Request(args.source_url, headers={"User-Agent": USER_AGENT})
        print("Downloading Princeton WordNet 3.0 database...")
        with urllib.request.urlopen(request, timeout=120) as response, cache.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)

    extract_root = cache.parent / "wordnet-3.0-extracted"
    extract_root.mkdir(parents=True, exist_ok=True)
    if not any(extract_root.rglob("data.noun")):
        with tarfile.open(cache, "r:gz") as archive:
            # Reject archive paths that could escape the extraction directory.
            base = extract_root.resolve()
            for member in archive.getmembers():
                destination = (extract_root / member.name).resolve()
                if destination != base and base not in destination.parents:
                    raise SystemExit("Unsafe path in WordNet archive; refusing extraction.")
            archive.extractall(extract_root)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    examples = list(iter_examples(extract_root, args.max_examples))
    if len(examples) < 100:
        raise SystemExit(f"Only {len(examples)} usable WordNet examples were parsed.")
    output.write_text("\n\n".join(examples) + "\n", encoding="utf-8")

    license_path = Path(args.license_output)
    license_path.parent.mkdir(parents=True, exist_ok=True)
    license_path.write_text(LICENSE_NOTICE + "\\n", encoding="utf-8")
    print(f"Imported {len(examples):,} WordNet lexical examples -> {output} ({output.stat().st_size:,} bytes)")
    print(f"Wrote the project-bundled WordNet license notice -> {license_path}")
    print("Compare this notice with the official current license before redistribution or commercial use.")
    print("WordNet entries are lexical reference data; they do not replace conversation training.")


if __name__ == "__main__":
    main()
