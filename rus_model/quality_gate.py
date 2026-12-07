"""Reject obviously unusable generated text before a RUS model artifact is accepted.

These checks combine basic readability with a small set of deterministic factual
checks for benchmark questions that have unambiguous expected answers. They are
not a substitute for human review or a measure of general intelligence.
"""
import argparse
import json
import re
from pathlib import Path


# Each group is a fact that must appear. Alternatives within a group allow
# natural wording without accepting answers that omit the underlying fact.
REQUIRED_FACTS = {
    "RUS-004": [[r"\b2\s*/\s*5\b", r"\b40\s*percent\b", r"\b0\.4\b"]],
    "RUS-006": [[r"\bno\b", r"\bdoes not follow\b", r"\bnot necessarily\b"]],
    "RUS-007": [[r"\b60\s*(?:dollars|usd)?\b"]],
    "RUS-008": [[r"\b50\b"], [r"\bkm\s*/\s*h\b", r"\bkilometers? per hour\b"]],
    "RUS-009": [[r"\bx\s*=\s*6\b", r"\bx\s+equals\s+6\b"]],
    "RUS-010": [[r"\b40\b"], [r"\b26\b"]],
    "RUS-027": [[r"\b72\b"]],
    "RUS-045": [[r"\b32\b"]],
    "RUS-046": [[r"\b3\s*/\s*8\b", r"\bthree eighths\b"]],
    "RUS-048": [[r"\b180\s*degrees\b", r"\b180°\b"]],
    "RUS-049": [[r"\bx\s*=\s*7\b", r"\bx\s+equals\s+7\b"]],
    "RUS-050": [[r"\bslope\b"], [r"\b2\b"]],
    "RUS-051": [
        [r"\bcarbon dioxide\b"], [r"\bwater\b"], [r"\boxygen\b"],
        [r"\bglucose\b", r"\bsugar\b"],
    ],
    "RUS-052": [
        [r"\belement\b"], [r"\bcompound\b"],
        [r"\boxygen\b"], [r"\bwater\b"],
    ],
    "RUS-053": [[r"\binertia\b"], [r"\bforce\b"]],
    "RUS-054": [[r"\btilt\b"], [r"\bsunlight\b"]],
    "RUS-055": [[r"\bprimary\b"], [r"\bsecondary\b"]],
    "RUS-056": [
        [r"\blegislative\b"], [r"\bexecutive\b"], [r"\bjudicial\b"],
    ],
    "RUS-057": [[r"\bequator\b"], [r"\bprime meridian\b"]],
    "RUS-058": [[r"\bscarcity\b"], [r"\bopportunity cost\b"]],
    "RUS-059": [
        [r"\bcommunication\b"], [r"\bteamwork\b"],
        [r"\bprofessionalism\b"], [r"\bproblem.solving\b"],
        [r"\breliability\b"],
    ],
    "RUS-061": [
        [r"\binput\b", r"\bconditionals?\b", r"\bloops?\b"],
        [r"\bvariables?\b", r"\bprint\b"],
    ],
    "RUS-062": [
        [r"\bteamwork\b"], [r"\bcommunication\b"],
        [r"\bsupporting ideas?\b", r"\bdetails?\b"],
    ],
}


def assess(text, minimum_words=4, vocabulary=None, minimum_vocabulary_coverage=0.85):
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
    if re.search(r"(.)\1{5,}", value):
        return False, "suspicious repeated-character sequence"
    if vocabulary is not None:
        coverage = sum(word.casefold() in vocabulary for word in words) / max(1, len(words))
        if coverage < minimum_vocabulary_coverage:
            return False, (
                f"too many words absent from the reviewed training vocabulary "
                f"({coverage:.0%}; need {minimum_vocabulary_coverage:.0%})"
            )
    return True, "basic text and vocabulary checks passed"


def assess_conversation(text, vocabulary=None):
    """Require at least two readable neural assistant turns in a transcript."""
    turns = re.findall(
        r"(?ms)^RUS:\s*(.*?)(?=^You:|^RUS:|\Z)",
        str(text),
    )
    if len(turns) < 2:
        return False, f"only {len(turns)} assistant turns found; need at least 2"
    for index, answer in enumerate(turns, 1):
        passed, reason = assess(answer, minimum_words=4, vocabulary=vocabulary)
        if not passed:
            return False, f"assistant turn {index} failed: {reason}"
    if not re.search(r"\b(input|conditionals?|loops?)\b", turns[0], flags=re.IGNORECASE):
        return False, "first turn did not recommend a relevant next Python topic"
    if not re.search(r"\b(conditionals?|if statements?|conditions?)\b", turns[1], flags=re.IGNORECASE):
        return False, "follow-up answer did not address conditionals"
    if not re.search(r"\b(program|code|decisions?|choose|different actions)\b", turns[1], flags=re.IGNORECASE):
        return False, "follow-up answer did not explain why conditionals are useful"
    return True, f"{len(turns)} readable and context-relevant assistant turns found"


def missing_required_facts(record):
    """Return required benchmark facts absent from one generated answer."""
    groups = REQUIRED_FACTS.get(str(record.get("id", "")), [])
    answer = str(record.get("answer", "")).casefold()
    missing = []
    for index, alternatives in enumerate(groups, 1):
        if not any(re.search(pattern, answer, flags=re.IGNORECASE) for pattern in alternatives):
            missing.append(f"required fact {index}")
    return missing


def main():
    parser = argparse.ArgumentParser(description="Run minimum RUS generated-text quality gates.")
    parser.add_argument("--sample", default="rus-sample.txt")
    parser.add_argument("--benchmark", default="evaluation/rus-benchmark.jsonl")
    parser.add_argument("--conversation", help="Optional multi-turn neural conversation transcript.")
    parser.add_argument("--corpus", default="data/train.txt", help="Reviewed training corpus used for a vocabulary-based readability check.")
    args = parser.parse_args()

    sample_path = Path(args.sample)
    benchmark_path = Path(args.benchmark)
    corpus_path = Path(args.corpus)
    if not sample_path.is_file() or not benchmark_path.is_file():
        raise SystemExit("Missing neural sample or benchmark output; cannot accept model artifacts.")
    if not corpus_path.is_file():
        raise SystemExit(f"Missing reviewed training corpus for vocabulary validation: {corpus_path}")
    vocabulary = {
        word.casefold()
        for word in re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", corpus_path.read_text(encoding="utf-8"))
    }
    if len(vocabulary) < 100:
        raise SystemExit("Training corpus vocabulary is too small for a meaningful readability check.")

    sample = sample_path.read_text(encoding="utf-8").strip()
    if sample.startswith("RUS:"):
        sample = sample[4:].strip()
    passed, reason = assess(sample, minimum_words=8, vocabulary=vocabulary)
    print(f"Conversation sample: {'PASS' if passed else 'FAIL'} — {reason}")
    if not passed:
        raise SystemExit("RUS generated sample failed basic readability checks.")

    if args.conversation:
        conversation_path = Path(args.conversation)
        if not conversation_path.is_file():
            raise SystemExit("Missing multi-turn neural conversation transcript.")
        passed, reason = assess_conversation(
            conversation_path.read_text(encoding="utf-8"), vocabulary=vocabulary
        )
        print(f"Multi-turn conversation: {'PASS' if passed else 'FAIL'} — {reason}")
        if not passed:
            raise SystemExit("RUS failed the multi-turn conversation gate.")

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
        passed, reason = assess(record.get("answer", ""), minimum_words=4, vocabulary=vocabulary)
        if not passed:
            raise SystemExit(f"{record['id']} ({record['category']}) failed: {reason}")
        missing = missing_required_facts(record)
        if missing:
            raise SystemExit(
                f"{record['id']} ({record['category']}) missed deterministic checks: "
                + ", ".join(missing)
            )
        records.append(record)

    if len(records) < 60:
        raise SystemExit(f"Only {len(records)} benchmark answers found; at least 60 are required.")
    print(f"Benchmark text sanity: PASS — {len(records)} non-empty, minimally readable answers.")
    print(f"Deterministic factual checks: PASS — {len(REQUIRED_FACTS)} benchmark answers.")
    print("These checks cover selected fixed facts only. Human review remains required.")


if __name__ == "__main__":
    main()
