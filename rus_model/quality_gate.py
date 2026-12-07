"""Reject obviously unusable generated text before a RUS model artifact is accepted.

These are minimum sanity checks, not a measure of intelligence or factual accuracy.
Human review of the full benchmark remains mandatory.
"""
import argparse
import json
import re
from pathlib import Path


def assess(text, minimum_words=4):
    value = " ".join(str(text).split())
    words = re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", value)
    if len(words) < minimum_words:
        return False, f"too few readable words ({len(words)}; need {minimum_words})"
    if len(value) < 12:
        return False, "output is too short"
    alpha_ratio = sum(character.isalpha() for character in value) / max(1, len(value))
    if alpha_ratio < 0.45:
        return False, f"alphabetic character ratio too low ({alpha_ratio:.2f})"
    if len(words) >= 8:
        unique_ratio = len({word.casefold() for word in words}) / len(words)
        if unique_ratio < 0.35:
            return False, f"excessive word repetition (unique ratio {unique_ratio:.2f})"
    if re.search(r"(.)\\1{5,}", value):
        return False, "suspicious repeated-character sequence"
    return True, "basic text sanity checks passed"


def main():
    parser = argparse.ArgumentParser(description="Run minimum RUS generated-text sanity gates.")
    parser.add_argument("--sample", default="rus-sample.txt")
    parser.add_argument("--benchmark", default="evaluation/rus-benchmark.jsonl")
    args = parser.parse_args()

    sample_path = Path(args.sample)
    benchmark_path = Path(args.benchmark)
    if not sample_path.is_file() or not benchmark_path.is_file():
        raise SystemExit("Missing neural sample or benchmark output; cannot accept model artifacts.")

    sample = sample_path.read_text(encoding="utf-8").strip()
    if sample.startswith("RUS:"):
        sample = sample[4:].strip()
    passed, reason = assess(sample, minimum_words=8)
    print(f"Conversation sample: {'PASS' if passed else 'FAIL'} — {reason}")
    if not passed:
        raise SystemExit("RUS generated sample failed basic readability checks.")

    records = []
    for line_number, line in enumerate(benchmark_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise SystemExit(f"Invalid benchmark JSON on line {line_number}: {error}")
        if not record.get("id") or not record.get("category") or not record.get("prompt"):
            raise SystemExit(f"Benchmark record on line {line_number} is missing required fields.")
        passed, reason = assess(record.get("answer", ""), minimum_words=4)
        if not passed:
            raise SystemExit(f"{record['id']} ({record['category']}) failed: {reason}")
        records.append(record)

    if len(records) < 60:
        raise SystemExit(f"Only {len(records)} benchmark answers found; at least 60 are required.")
    print(f"Benchmark text sanity: PASS — {len(records)} non-empty, minimally readable answers.")
    print("This gate catches obvious output failures only. It does not certify correctness or intelligence.")


if __name__ == "__main__":
    main()
