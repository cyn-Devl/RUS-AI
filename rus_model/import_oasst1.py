"""Import a conservative English-only subset of the OpenAssistant OASST1 corpus.

The RUS model remains trained from random initialization. This imports permitted
training text; it does not call or use another model at inference time.
"""
import argparse
import gzip
import json
import urllib.request
from collections import defaultdict
from pathlib import Path

SOURCE_URL = (
    "https://huggingface.co/datasets/OpenAssistant/oasst1/resolve/main/"
    "2023-04-12_oasst_ready.messages.jsonl.gz"
)
USER_AGENT = "RUS-AI-training-data-import/1.0"
SENSITIVE_LABEL_LIMITS = {
    "spam": 0.0,
    "lang_mismatch": 0.0,
    "pii": 0.0,
    "not_appropriate": 0.0,
    "hate_speech": 0.0,
    "sexual_content": 0.0,
    "violence": 0.0,
}


def score_map(message):
    labels = message.get("labels") or {}
    if isinstance(labels, list):
        labels = {
            item.get("name"): item.get("value")
            for item in labels if isinstance(item, dict)
        }
    elif (
        isinstance(labels, dict)
        and isinstance(labels.get("name"), list)
        and isinstance(labels.get("value"), list)
    ):
        # The official OASST1 JSONL export stores labels as parallel arrays.
        labels = dict(zip(labels["name"], labels["value"]))
    normalized = {}
    for name, value in labels.items():
        if isinstance(value, dict):
            value = value.get("value")
        normalized[name] = value
    return normalized


def acceptable(message, min_review_count):
    if message.get("lang") != "en":
        return False
    if message.get("deleted") is not False:
        return False
    if message.get("review_result") is not True:
        return False
    if message.get("synthetic") is not False:
        return False
    if int(message.get("review_count") or 0) < min_review_count:
        return False
    text = (message.get("text") or "").strip()
    if len(text) < 3 or len(text) > 5000:
        return False

    labels = score_map(message)
    # Missing moderation fields are not treated as a clean result.
    for name, limit in SENSITIVE_LABEL_LIMITS.items():
        value = labels.get(name)
        if value is None or float(value) > limit:
            return False

    detoxify = message.get("detoxify")
    if not isinstance(detoxify, dict):
        return False
    limits = {
        "toxicity": 0.25,
        "severe_toxicity": 0.05,
        "obscene": 0.05,
        "identity_attack": 0.05,
        "insult": 0.10,
        "threat": 0.05,
        "sexual_explicit": 0.01,
    }
    for name, limit in limits.items():
        value = detoxify.get(name)
        if value is None or float(value) > limit:
            return False
    return True


def conversation_paths(messages, min_review_count):
    """Return one longest reviewed assistant path per conversation tree.

    Selecting one leaf path per root prevents repeated prefixes from being
    emitted as separate examples that could leak across train/validation splits.
    """
    by_id = {item["message_id"]: item for item in messages if item.get("message_id")}
    children = defaultdict(list)
    for item in by_id.values():
        parent = item.get("parent_id")
        if parent in by_id:
            children[parent].append(item["message_id"])

    best_by_root = {}
    for item in by_id.values():
        if item.get("role") != "assistant" or children.get(item.get("message_id")):
            continue
        if not acceptable(item, min_review_count):
            continue

        chain = []
        current = item
        visited = set()
        valid = True
        while current:
            current_id = current.get("message_id")
            if current_id in visited or not acceptable(current, min_review_count):
                valid = False
                break
            visited.add(current_id)
            chain.append(current)
            parent_id = current.get("parent_id")
            current = by_id.get(parent_id) if parent_id else None

        if not valid:
            continue
        chain.reverse()
        if not chain or chain[0].get("role") != "prompter":
            continue
        if len(chain) % 2 != 0:
            continue
        if any(
            (left.get("role"), right.get("role")) != ("prompter", "assistant")
            for left, right in zip(chain[::2], chain[1::2])
        ):
            continue

        lines = []
        for message in chain[-12:]:
            role = "User" if message["role"] == "prompter" else "RUS"
            text = " ".join(message["text"].split())
            lines.append(f"{role}: {text}")
        block = "\n".join(lines)
        root_id = chain[0]["message_id"]
        previous = best_by_root.get(root_id)
        if previous is None or len(block) > len(previous):
            best_by_root[root_id] = block

    # Each root tree becomes exactly one blank-line-delimited training example.
    return [best_by_root[key] for key in sorted(best_by_root)]


def main():
    parser = argparse.ArgumentParser(description="Import filtered OASST1 English conversations.")
    parser.add_argument("--output", default="data/raw/oasst1_en_filtered.txt")
    parser.add_argument("--source", default=SOURCE_URL)
    parser.add_argument("--min-review-count", type=int, default=2)
    parser.add_argument("--keep-download", action="store_true")
    args = parser.parse_args()

    if args.min_review_count < 1:
        raise SystemExit("--min-review-count must be at least 1.")

    cache = Path("data/cache/oasst1-ready.messages.jsonl.gz")
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        request = urllib.request.Request(
            args.source, headers={"User-Agent": USER_AGENT}
        )
        print("Downloading the official OASST1 ready-message export...")
        with urllib.request.urlopen(request, timeout=60) as response, cache.open("wb") as target:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)

    messages = []
    with gzip.open(cache, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                messages.append(json.loads(line))

    conversations = conversation_paths(messages, args.min_review_count)
    if not conversations:
        raise SystemExit(
            "No conversations passed the conservative filters. "
            "Inspect the source schema and filters; do not silently loosen them."
        )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(conversations) + "\n", encoding="utf-8")
    print(f"Imported {len(conversations):,} filtered English conversation paths.")
    print(f"Output: {output} ({output.stat().st_size:,} bytes)")
    print("Review the imported text before training. Automated content filters are imperfect.")
    if not args.keep_download:
        print(f"Source cache retained at {cache} for reproducible re-imports.")


if __name__ == "__main__":
    main()
