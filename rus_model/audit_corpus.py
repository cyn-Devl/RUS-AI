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

ROLE_RE = re.compile(r"(?m)^[ \t]*(User|RUS)\s*:", re.IGNORECASE)
TURN_RE = re.compile(
    r"(?ims)^[ \t]*(User|RUS)\s*:\s*(.*?)(?=^[ \t]*(?:User|RUS)\s*:|\Z)"
)
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]*")
REPLACEMENT = "\ufffd"


def audit_text(text):
    documents = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    normalized = [" ".join(item.casefold().split()) for item in documents]
    assistant_chars = []
    assistant_word_counts = []
    role_labeled = 0
    assistant_turns = 0
    user_turns = 0
    malformed_role_order = 0
    documents_without_assistant = 0

    for document in documents:
        turns = [(match.group(1).lower(), match.group(2).strip())
                 for match in TURN_RE.finditer(document)]
        roles = [role for role, _ in turns]
        if roles:
            role_labeled += 1
            assistant_turns += roles.count("rus")
            user_turns += roles.count("user")
            if "rus" not in roles:
                documents_without_assistant += 1
            if any(left == right for left, right in zip(roles, roles[1:])):
                malformed_role_order += 1
        else:
            documents_without_assistant += 1
        for role, answer in turns:
            if role == "rus" and answer:
                assistant_chars.append(len(answer))
                assistant_word_counts.append(len(WORD_RE.findall(answer)))

    words = WORD_RE.findall(text)
    word_counts = Counter(word.casefold() for word in words)
    total_bytes = len(text.encode("utf-8"))
    unique_documents = len(set(normalized))
    printable_chars = sum(character.isprintable() or character in "\n\r\t" for character in text)
    report = {
        "bytes": total_bytes,
        "documents": len(documents),
        "unique_documents": unique_documents,
        "duplicate_documents": len(documents) - unique_documents,
        "role_labeled_documents": role_labeled,
        "documents_without_assistant_response": documents_without_assistant,
        "assistant_turns": assistant_turns,
        "user_turns": user_turns,
        "malformed_consecutive_role_labels": malformed_role_order,
        "assistant_response_count": len(assistant_chars),
        "assistant_response_chars_median": statistics.median(assistant_chars) if assistant_chars else 0,
        "assistant_response_chars_min": min(assistant_chars, default=0),
        "assistant_response_chars_max": max(assistant_chars, default=0),
        "assistant_response_words_median": statistics.median(assistant_word_counts) if assistant_word_counts else 0,
        "short_assistant_responses_under_8_words": sum(count < 8 for count in assistant_word_counts),
        "word_count": len(words),
        "unique_word_count": len(word_counts),
        "word_type_token_ratio": round(len(word_counts) / max(1, len(words)), 4),
        "printable_character_ratio": round(printable_chars / max(1, len(text)), 4),
        "replacement_character_count": text.count(REPLACEMENT),
        "nul_character_count": text.count("\x00"),
        "top_20_words": word_counts.most_common(20),
    }
    return report


def main():
    parser = argparse.ArgumentParser(description="Audit the prepared RUS training corpus.")
    parser.add_argument("--input", default="data/train.txt")
    parser.add_argument("--output", default="evaluation/corpus-audit.json")
    parser.add_argument("--min-bytes", type=int, default=0)
    parser.add_argument("--min-documents", type=int, default=0)
    parser.add_argument("--min-assistant-turns", type=int, default=0)
    parser.add_argument("--min-unique-words", type=int, default=0)
    parser.add_argument("--max-duplicate-ratio", type=float, default=1.0)
    args = parser.parse_args()
    if not 0.0 <= args.max_duplicate_ratio <= 1.0:
        raise SystemExit("--max-duplicate-ratio must be between 0 and 1.")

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
    print(f"Dialogue: {report['role_labeled_documents']:,} role-labeled documents, "
          f"{report['assistant_turns']:,} assistant / {report['user_turns']:,} user turns")
    print(f"Assistant answers: median {report['assistant_response_words_median']} words; "
          f"{report['short_assistant_responses_under_8_words']:,} shorter than 8 words")
    print(f"Words: {report['word_count']:,} total / {report['unique_word_count']:,} unique "
          f"(type-token ratio {report['word_type_token_ratio']:.4f})")
    print(f"Text anomalies: {report['replacement_character_count']:,} replacement chars, "
          f"{report['nul_character_count']:,} NUL chars; printable ratio "
          f"{report['printable_character_ratio']:.4f}")
    print(f"Full report: {destination}")
    print("This is a composition audit, not a model-quality score.")

    failures = []
    checks = (
        ("bytes", args.min_bytes, report["bytes"]),
        ("documents", args.min_documents, report["unique_documents"]),
        ("assistant turns", args.min_assistant_turns, report["assistant_turns"]),
        ("unique words", args.min_unique_words, report["unique_word_count"]),
    )
    for label, minimum, actual in checks:
        if actual < minimum:
            failures.append(f"{label}: {actual:,} found; need at least {minimum:,}")
    duplicate_ratio = report["duplicate_documents"] / max(1, report["documents"])
    if duplicate_ratio > args.max_duplicate_ratio:
        failures.append(
            f"duplicate document ratio: {duplicate_ratio:.1%}; "
            f"maximum is {args.max_duplicate_ratio:.1%}"
        )
    if report["replacement_character_count"] or report["nul_character_count"]:
        failures.append("corpus contains replacement or NUL characters")
    if failures:
        raise SystemExit("Corpus readiness gate failed:\\n- " + "\\n- ".join(failures))
    if any((args.min_bytes, args.min_documents, args.min_assistant_turns, args.min_unique_words)):
        print("Corpus readiness gate: PASS")


if __name__ == "__main__":
    main()
