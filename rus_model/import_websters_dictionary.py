"""Import the U.S.-public-domain Webster's Unabridged Dictionary text.

Project Gutenberg eBook 29765 is identified as public domain in the USA.
The importer strips Gutenberg headers/footers and trademark references from
the training text, while preserving source and rights notes separately.
"""
import argparse
import hashlib
import re
import urllib.request
from pathlib import Path

SOURCE_URL = "https://www.gutenberg.org/ebooks/29765.txt.utf-8"
SOURCE_PAGE = "https://www.gutenberg.org/ebooks/29765"
LICENSE_URL = "https://www.gutenberg.org/policy/license.html"
USER_AGENT = "RUS-AI-Webster-Dictionary-Importer/1.0"
MAX_DOWNLOAD_BYTES = 80 * 1024 * 1024
ATTRIBUTION = (
    "Webster's Unabridged Dictionary, compiled by various authors, Project "
    "Gutenberg eBook 29765, https://www.gutenberg.org/ebooks/29765. "
    "The catalog identifies this work as public domain in the United States. "
    "The Project Gutenberg header and trademark references were removed from "
    "the training text; verify territorial rights before use outside the USA."
)


def extract_body(text):
    """Return the book body, excluding Project Gutenberg boilerplate."""
    start = re.search(
        r"\*\*\*\s*START OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*\*\*",
        text,
        flags=re.IGNORECASE,
    )
    if not start:
        raise ValueError("Project Gutenberg start marker was not found.")
    body = text[start.end():]
    end = re.search(
        r"\*\*\*\s*END OF (?:THE|THIS) PROJECT GUTENBERG EBOOK[^*]*\*\*\*",
        body,
        flags=re.IGNORECASE,
    )
    if not end:
        raise ValueError("Project Gutenberg end marker was not found.")
    body = body[:end.start()]
    # Normalize line endings and remove residual Gutenberg references/headers.
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    body = re.sub(r"(?im)^\s*project gutenberg.*$", "", body)
    body = re.sub(r"(?im)^\s*www\.gutenberg\.org.*$", "", body)
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n{3,}", "\n\n", body)
    return body.strip()


def chunk_dictionary(text, max_chars=1800):
    """Create bounded, paragraph-aligned chunks without inventing definitions."""
    if max_chars < 300:
        raise ValueError("max_chars must be at least 300.")
    paragraphs = [
        " ".join(part.split())
        for part in re.split(r"\n\s*\n", text)
        if part.strip()
    ]
    chunks = []
    current = ""
    for paragraph in paragraphs:
        # Split unusually long paragraphs on line/sentence boundaries.
        fragments = [paragraph]
        if len(paragraph) > max_chars:
            fragments = re.split(r"(?<=[.;!?])\s+(?=[A-Z])", paragraph)
        for fragment in fragments:
            fragment = fragment.strip()
            if not fragment:
                continue
            if len(fragment) > max_chars:
                for offset in range(0, len(fragment), max_chars):
                    piece = fragment[offset:offset + max_chars].strip()
                    if piece:
                        if current:
                            chunks.append(current)
                            current = ""
                        chunks.append(piece)
                continue
            candidate = f"{current}\n\n{fragment}" if current else fragment
            if len(candidate) > max_chars:
                if current:
                    chunks.append(current)
                current = fragment
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def download_text(path, source_url=SOURCE_URL):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        raw = path.read_bytes()
        if len(raw) > MAX_DOWNLOAD_BYTES:
            raise SystemExit("Cached dictionary file exceeds the 80 MB safety limit.")
        if b"*** START OF" in raw and b"*** END OF" in raw:
            print("Using cached Webster dictionary source.")
            return
        raise SystemExit(
            "Cached Webster dictionary file is invalid. Move it aside before retrying."
        )

    temporary = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(source_url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    size = 0
    print("Downloading Webster's Unabridged Dictionary from Project Gutenberg...", flush=True)
    try:
        with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_DOWNLOAD_BYTES:
                    raise ValueError("Dictionary download exceeded the 80 MB safety limit.")
                target.write(chunk)
                digest.update(chunk)
        raw = temporary.read_bytes()
        if b"*** START OF" not in raw or b"*** END OF" not in raw:
            raise ValueError("Downloaded file does not look like the expected Gutenberg ebook.")
        temporary.replace(path)
        print(f"Downloaded {size:,} bytes; SHA-256 {digest.hexdigest()}", flush=True)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def main():
    parser = argparse.ArgumentParser(
        description="Import U.S.-public-domain Webster's Unabridged Dictionary."
    )
    parser.add_argument("--archive", default="data/cache/websters-unabridged-29765.txt")
    parser.add_argument("--output", default="data/raw/websters_unabridged_29765.txt")
    parser.add_argument("--license-output", default="data/licenses/WEBSTERS-29765-RIGHTS.txt")
    parser.add_argument("--max-chars", type=int, default=1800)
    parser.add_argument("--source-url", default=SOURCE_URL)
    args = parser.parse_args()

    download_text(args.archive, args.source_url)
    raw = Path(args.archive).read_text(encoding="utf-8-sig")
    body = extract_body(raw)
    chunks = chunk_dictionary(body, args.max_chars)
    if len(chunks) < 100:
        raise SystemExit(
            f"Only {len(chunks)} dictionary chunks were extracted; inspect the source formatting."
        )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")
    notice = Path(args.license_output)
    notice.parent.mkdir(parents=True, exist_ok=True)
    notice.write_text(
        ATTRIBUTION + "\nSource page: " + SOURCE_PAGE
        + "\nRights information: " + LICENSE_URL
        + "\nDownloaded archive SHA-256: "
        + hashlib.sha256(Path(args.archive).read_bytes()).hexdigest()
        + "\n",
        encoding="utf-8",
    )
    print(f"Imported {len(chunks):,} bounded dictionary passages -> {output}")
    print(f"Rights note -> {notice}")
    print("This is a historical dictionary; use modern sources for current usage.")


if __name__ == "__main__":
    main()
