"""Import Open English Wordnet 2025 definitions and examples into RUS.

The source is CC BY 4.0. This adds lexical training text only; RUS keeps its
own randomly initialized neural architecture and weights.
"""
import argparse
import gzip
import hashlib
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCE_URL = (
    "https://github.com/globalwordnet/english-wordnet/releases/download/"
    "2025-edition/english-wordnet-2025.xml.gz"
)
SOURCE_SHA256 = "9ca6d1dcb75f822fdd66617f7d9da48142ace38dd544d6ad5e2feca1674ad3fe"
PROJECT_URL = "https://github.com/globalwordnet/english-wordnet"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
USER_AGENT = "RUS-AI-Open-English-Wordnet-Importer/1.0"
ATTRIBUTION = (
    "Open English Wordnet 2025, Global Wordnet Association community, "
    "https://github.com/globalwordnet/english-wordnet, licensed under CC BY 4.0. "
    "Changes: converted lexical definitions and examples into RUS training Q&A text."
)


def local_name(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def child_text(node, wanted):
    for child in node:
        if local_name(child.tag) == wanted:
            value = " ".join("".join(child.itertext()).split())
            if value:
                return value
    return ""


def parse_wordnet_xml(root, max_examples=150000):
    """Yield one question-answer example for each usable lemma/synset pair."""
    synsets = {}
    for node in root.iter():
        if local_name(node.tag) != "Synset":
            continue
        synset_id = node.attrib.get("id")
        definition = child_text(node, "Definition")
        examples = [
            " ".join("".join(item.itertext()).split())
            for item in node
            if local_name(item.tag) == "Example"
        ]
        examples = [value.strip(' \\"') for value in examples if value.strip(' \\"')]
        if synset_id and definition:
            synsets[synset_id] = (definition, examples)

    emitted = 0
    seen = set()
    for node in root.iter():
        if local_name(node.tag) != "LexicalEntry":
            continue
        lemma_node = next(
            (item for item in node if local_name(item.tag) == "Lemma"),
            None,
        )
        if lemma_node is None:
            continue
        lemma = " ".join((lemma_node.attrib.get("writtenForm") or "").split())
        if not re.fullmatch(r"[A-Za-z][A-Za-z' -]{0,48}", lemma):
            continue
        for sense in node:
            if local_name(sense.tag) != "Sense":
                continue
            synset = sense.attrib.get("synset")
            if synset not in synsets:
                continue
            definition, examples = synsets[synset]
            key = (lemma.casefold(), definition.casefold())
            if key in seen:
                continue
            seen.add(key)
            answer = f"One meaning of {lemma!r} is: {definition}"
            if examples:
                answer += f" Example: {examples[0]}"
            yield f"User: What does {lemma} mean?\\nRUS: {answer} <|end_of_turn|>"
            emitted += 1
            if emitted >= max_examples:
                return


def download_source(path, source_url=SOURCE_URL):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual == SOURCE_SHA256:
            print("Using verified cached Open English Wordnet archive.", flush=True)
            return
        raise SystemExit(
            f"Cached Open English Wordnet checksum mismatch: {actual}. "
            "Move the invalid cache before downloading again."
        )

    temporary = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(source_url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    print("Downloading Open English Wordnet 2025 (about 11 MB)...", flush=True)
    try:
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != SOURCE_SHA256:
            raise SystemExit(
                f"Open English Wordnet SHA-256 mismatch: expected {SOURCE_SHA256}, got {actual}."
            )
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Download and import CC BY 4.0 Open English Wordnet 2025."
    )
    parser.add_argument("--archive", default="data/cache/open-english-wordnet-2025.xml.gz")
    parser.add_argument("--output", default="data/raw/open_english_wordnet_2025.txt")
    parser.add_argument("--license-output", default="data/licenses/OPEN-ENGLISH-WORDNET-2025-ATTRIBUTION.txt")
    parser.add_argument("--max-examples", type=int, default=150000)
    parser.add_argument("--source-url", default=SOURCE_URL)
    args = parser.parse_args()
    if args.max_examples < 100:
        raise SystemExit("--max-examples must be at least 100.")

    download_source(args.archive, args.source_url)
    with gzip.open(args.archive, "rb") as handle:
        root = ET.parse(handle).getroot()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output.open("w", encoding="utf-8") as target:
        for example in parse_wordnet_xml(root, args.max_examples):
            target.write(example + "\\n\\n")
            count += 1
    if count < 100:
        output.unlink(missing_ok=True)
        raise SystemExit(
            f"Only {count} lexical examples were extracted; inspect the upstream XML schema."
        )

    notice = Path(args.license_output)
    notice.parent.mkdir(parents=True, exist_ok=True)
    notice.write_text(
        ATTRIBUTION + "\\nLicense: CC BY 4.0 (" + LICENSE_URL + ")\\n",
        encoding="utf-8",
    )
    print(f"Imported {count:,} Open English Wordnet definition examples -> {output}")
    print(f"Attribution notice -> {notice}")
    print(f"Project: {PROJECT_URL}")
    print(f"License: {LICENSE_URL}")
    print("These are lexical examples, not conversational training or pretrained model weights.")


if __name__ == "__main__":
    main()
