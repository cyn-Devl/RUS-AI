"""Audit the prepared RUS corpus before spending time on a training run.

This reports corpus composition and obvious text-quality signals. It does not
judge factual correctness, licensing, or whether examples teach useful behavior.
"""
import argparse
import json
import re
import statistics
from collections import Counter
from pathlib import Path


ROLE_RE = re.compile(r"(?m)^\s*(User|RUS)\s*:", re.IGNORECASE)
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
REPLACEMENT = "\ufffd"


def audit_text(text):
    documents = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    normalized = [" ".join(item.casefold().split()) for item in documents]
    role_documents = 0
    assistant_turns = 0
    assistant_chars = []
    for document in documents:
        roles = [m.group(1).lower() for m in ROLE_RE.finditer(document)]
        if roles:
            role_documents += 1
            assistant_turns += roles.count("rus")
            for match in re.finditer(
                r"(?ims)^\s*RUS\s*:\s*(.*?)(?=^\s*(?:User|RUS)\s*:|\Z)",
                document,
            ):
                answer = match.group(1).strip()
                if answer:
                    assistant_chars.append(len(answer))

    words = WORD_RE.findall(text)
    word_counts = Counter(word.casefold() for word in words)
    total_bytes = len(text.encode("utf-8"))
    unique_documents = len(set(normalized))
    report = {
        "bytes": total_bytes,
        "documents": len(documents),
        "unique_documents": unique_documents,
        "duplicate_documents": len(documents) - unique_documents,
        "role_labeled_documents": role_documents,
        "assistant_turns": assistant_turns,
        "assistant_response_count": len(assistant_chars),
        "assistant_response_chars_median": (
            statistics.median(assistant_chars) if assistant_chars else 0
        ),
        "word_count": len(words),
        "unique_word_count": len(word_counts),
        "word_type_token_ratio": round(len(word_counts) / max(1, len(words)), 4),
        "replacement_character_count": text.count(REPLACEMENT),
        "nul_character_count": text.count("\x00"),
        "top_20_words": word_counts.most_common(20),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description="Audit the prepared RUS training corpus.")
    parser.add_argument("--input", default="data/train.txt")
    parser.add_argument("--output", default="evaluation/corpus-audit.json")
    args = parser.parse_args()

    source = Path(args.input)
    if not source.is_file():
        raise SystemExit(f"Corpus not found: {source}")
    text = source.read_text(encoding="utf-8")
    report = audit_text(text)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Corpus: {source}")
    print(f"Size: {report['bytes']:,} bytes")
    print(f"Documents: {report['documents']:,} ({report['unique_documents']:,} unique)")
    print(
        f"Dialogue: {report['role_labeled_documents']:,} role-labeled documents, "
        f"{report['assistant_turns']:,} assistant turns"
    )
    print(
        f"Words: {report['word_count']:,} total / "
        f"{report['unique_word_count']:,} unique "
        f"(type-token ratio {report['word_type_token_ratio']:.4f})"
    )
    print(
        f"Text anomalies: {report['replacement_character_count']:,} replacement chars, "
        f"{report['nul_character_count']:,} NUL chars"
    )
    print(f"Full report: {destination}")
    print("This is a composition audit, not a model-quality score.")


if __name__ == "__main__":
    main()
