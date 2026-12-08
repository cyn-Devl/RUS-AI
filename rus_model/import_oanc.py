"""Import the openly licensed Open American National Corpus into RUS.

Downloads the official OANC UTF-8 XML archive, verifies its published SHA-256,
and converts primary corpus documents into bounded plain-text training blocks.
No third-party model or API is used.
"""
import argparse
import hashlib
import html
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

SOURCE_URL = (
    "https://github.com/nancyide/anc-website/releases/download/"
    "datasets-2026-09-25/OANC-1.0.1-UTF8.zip"
)
SOURCE_SHA256 = "1a5c37b0227c176d2c5a00f23721e70e7489782e31ba14e58e47f56eff04d24f"
LICENSE_URL = "https://anc.org/OANC/"
USER_AGENT = "RUS-AI-OANC-Importer/1.0"
EXCLUDED_PARTS = {"annotation", "annotations", "graf", "metadata", "tool", "tools"}


def clean_text(raw):
    """Extract readable text from UTF-8 plain text or ANC XML."""
    decoded = raw.decode("utf-8-sig", errors="replace")
    if decoded.lstrip().startswith("<"):
        try:
            root = ET.fromstring(decoded)
            paragraphs = []
            for node in root.iter():
                tag = node.tag.rsplit("}", 1)[-1].lower() if isinstance(node.tag, str) else ""
                if tag in {"p", "paragraph"}:
                    paragraph = " ".join(part.strip() for part in node.itertext() if part.strip())
                    if paragraph:
                        paragraphs.append(paragraph)
            if paragraphs:
                decoded = "\\n\\n".join(paragraphs)
            else:
                decoded = " ".join(part.strip() for part in root.itertext() if part.strip())
        except ET.ParseError:
            decoded = re.sub(r"<[^>]+>", " ", decoded)
    decoded = html.unescape(decoded)
    decoded = decoded.replace("\u00a0", " ")
    decoded = re.sub(r"[ \t\r\f\v]+", " ", decoded)
    decoded = re.sub(r" *\n *", "\n", decoded)
    decoded = re.sub(r"\n{3,}", "\n\n", decoded)
    return decoded.strip()


def chunk_document(text, max_chars=1200):
    """Split long documents near sentence boundaries for useful training windows."""
    paragraphs = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"\n\s*\n", text)]
    sentences = []
    for paragraph in paragraphs:
        if not paragraph:
            continue
        pieces = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", paragraph)
        sentences.extend(piece.strip() for piece in pieces if piece.strip())

    blocks = []
    current = ""
    for sentence in sentences:
        # A single very long sentence is split at whitespace, never discarded.
        fragments = []
        while len(sentence) > max_chars:
            cut = sentence.rfind(" ", 0, max_chars + 1)
            if cut < max_chars // 2:
                cut = max_chars
            fragments.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            fragments.append(sentence)
        for fragment in fragments:
            candidate = f"{current} {fragment}".strip()
            if current and len(candidate) > max_chars:
                blocks.append(current)
                current = fragment
            else:
                current = candidate
    if current:
        blocks.append(current)
    return [block for block in blocks if len(block.split()) >= 5]


def is_primary_text_member(name):
    path = name.replace("\\", "/").lower()
    parts = [part for part in path.split("/") if part]
    if not parts or any(part in EXCLUDED_PARTS for part in parts):
        return False
    if any(part.startswith(".") for part in parts):
        return False
    return path.endswith((".xml", ".txt"))


def iter_archive_documents(archive_path, max_files=0):
    """Yield bounded documents without extracting archive members to disk."""
    seen = set()
    files_seen = 0
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            if info.is_dir() or not is_primary_text_member(info.filename):
                continue
            if max_files and files_seen >= max_files:
                break
            files_seen += 1
            try:
                text = clean_text(archive.read(info))
            except (OSError, RuntimeError, zipfile.BadZipFile):
                continue
            for block in chunk_document(text):
                key = " ".join(block.casefold().split())
                if key in seen:
                    continue
                seen.add(key)
                yield block


def download_archive(path, source_url=SOURCE_URL):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        digest = hashlib.sha256()
        with path.open("rb") as cached:
            for chunk in iter(lambda: cached.read(1024 * 1024), b""):
                digest.update(chunk)
        digest = digest.hexdigest()
        if digest == SOURCE_SHA256:
            print("Using verified cached OANC archive.", flush=True)
            return
        raise SystemExit(
            f"Cached OANC archive checksum mismatch: {digest}. "
            "Move the invalid cache before downloading again."
        )

    temporary = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(source_url, headers={"User-Agent": USER_AGENT})
    print("Downloading the official OANC archive (about 334 MB)...", flush=True)
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                digest.update(chunk)
        actual = digest.hexdigest()
        if actual != SOURCE_SHA256:
            raise SystemExit(
                f"OANC SHA-256 mismatch: expected {SOURCE_SHA256}, received {actual}. "
                "The archive was not accepted."
            )
        temporary.replace(path)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Download and prepare openly licensed OANC English text for RUS."
    )
    parser.add_argument("--archive", default="data/cache/OANC-1.0.1-UTF8.zip")
    parser.add_argument("--output", default="data/raw/oanc_english_open.txt")
    parser.add_argument("--source-url", default=SOURCE_URL)
    parser.add_argument("--max-files", type=int, default=0, help="Optional file limit for a small trial; 0 imports all.")
    args = parser.parse_args()
    if args.max_files < 0:
        raise SystemExit("--max-files cannot be negative.")

    download_archive(args.archive, args.source_url)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with output.open("w", encoding="utf-8") as handle:
        for document in iter_archive_documents(args.archive, args.max_files):
            handle.write(document + "\n\n")
            count += 1
            if count % 10000 == 0:
                print(f"Prepared {count:,} OANC text blocks...", flush=True)

    if count < 100:
        output.unlink(missing_ok=True)
        raise SystemExit(
            f"Only {count} usable blocks were extracted. "
            "Check the archive layout before using this dataset."
        )
    print(f"Imported {count:,} unique OANC text blocks -> {output}")
    print(f"Output size: {output.stat().st_size:,} bytes")
    print("Source: Open American National Corpus (OANC), including spoken and written English.")
    print(f"License and use terms: {LICENSE_URL}")
    print("Review the generated file and preserve OANC attribution before training or redistribution.")


if __name__ == "__main__":
    main()
