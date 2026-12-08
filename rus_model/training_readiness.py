"""Estimate whether the prepared corpus can support each RUS model tier.

Without a fitted tokenizer, token counts are explicitly estimates derived from
UTF-8 bytes. Pass --tokenizer for exact counts. This is a planning gate, not a
claim that token quantity alone guarantees model quality.
"""
import argparse
import json
import math
import re
from pathlib import Path

from rus_model.tokenizer import ByteBPETokenizer

WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
ROLE = re.compile(r"(?m)^[ \t]*(User|RUS)\s*:", re.IGNORECASE)
TURN = re.compile(r"(?ims)^[ \t]*(User|RUS)\s*:\s*(.*?)(?=^[ \t]*(?:User|RUS)\s*:|\Z)")


def count_tokens(documents, tokenizer=None):
    if tokenizer is None:
        return sum(len(doc.encode("utf-8")) for doc in documents)
    return sum(len(tokenizer.encode(doc)) for doc in documents)


def parameter_count(tier):
    width, layers, vocab, context = (tier[k] for k in ("width", "layers", "vocab_size", "context"))
    hidden = ((8 * width // 3 + 7) // 8) * 8
    per_block = 4 * width * width + 3 * width * hidden + 7 * width + 2 * hidden
    return vocab * width + context * width + width + layers * per_block


def analyze(text, tiers, tokenizer=None, ratio=10, batch_size=1, context=None, max_steps=15000):
    docs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    normalized = [" ".join(doc.casefold().split()) for doc in docs]
    unique_docs = list(dict.fromkeys(docs))
    words = WORD.findall(text)
    dialogue_docs = [d for d in unique_docs if len(ROLE.findall(d)) >= 2 and
                     {m.group(1).lower() for m in ROLE.finditer(d)} >= {"user", "rus"}]
    plain_docs = [d for d in unique_docs if not ROLE.search(d)]
    if tokenizer is None:
        # English byte-BPE typically compresses multiple UTF-8 bytes into one
        # token. 0.30 is deliberately conservative for planning, not a count.
        all_tokens = round(count_tokens(unique_docs) * 0.30)
        pretrain_tokens = round(count_tokens(plain_docs) * 0.30)
        chat_tokens = round(count_tokens(dialogue_docs) * 0.30)
        token_method = "estimated_bpe_tokens_from_utf8_bytes_at_0.30"
    else:
        all_tokens = count_tokens(unique_docs, tokenizer)
        pretrain_tokens = count_tokens(plain_docs, tokenizer)
        chat_tokens = count_tokens(dialogue_docs, tokenizer)
        token_method = "exact_existing_tokenizer"
    unique_words = len({word.casefold() for word in words})
    duplicate_ratio = (len(docs) - len(unique_docs)) / max(1, len(docs))
    candidates = []
    tier_rows = []
    for tier in tiers["tiers"]:
        params = tier.get("estimated_parameters") or parameter_count(tier)
        required = params * ratio
        available = pretrain_tokens
        active_context = context or tier["context"]
        tier_batch_size = min(batch_size, {"rusaric": 4, "rus-200m": 1}.get(tier["id"], batch_size))
        compute_budget = max_steps * tier_batch_size * active_context
        effective_tokens = min(available, compute_budget)
        enough = effective_tokens >= required
        optimizer_floor_bytes = params * 16  # FP32 weights + gradients + two FP32 Adam moments.
        activation_estimate_bytes = tier_batch_size * active_context * tier["width"] * tier["layers"] * 4
        tier_rows.append({
            "id": tier["id"], "parameters": params, "pretraining_tokens": available,
            "effective_training_token_budget": effective_tokens,
            "max_training_tokens_at_step_budget": compute_budget,
            "batch_size_assumed": tier_batch_size,
            "target_tokens_at_ratio": required, "meets_token_target": enough,
            "estimated_steps_at_batch_context": math.ceil(required / max(1, tier_batch_size * active_context)),
            "fp32_adamw_parameter_optimizer_floor_gib": round(optimizer_floor_bytes / (1024 ** 3), 3),
            "rough_activation_estimate_gib": round(activation_estimate_bytes / (1024 ** 3), 3),
        })
        if enough:
            candidates.append((params, tier["id"]))
    recommended = max(candidates)[1] if candidates else "rus-base"
    base = next(row for row in tier_rows if row["id"] == "rus-base")
    return {
        "documents": len(docs), "unique_documents": len(unique_docs),
        "duplicate_ratio": round(duplicate_ratio, 5), "unique_words": unique_words,
        "pretraining_documents": len(plain_docs), "conversation_documents": len(dialogue_docs),
        "estimated_or_exact_total_tokens": all_tokens,
        "pretraining_tokens": pretrain_tokens, "conversation_tokens": chat_tokens,
        "token_count_method": token_method, "tokenizer_vocab_size": tokenizer.vocab_size if tokenizer else None,
        "token_parameter_ratio_for_base": round(pretrain_tokens / max(1, base["parameters"]), 4),
        "minimum_target_ratio": ratio, "max_training_steps": max_steps, "tier_assessments": tier_rows,
        "recommended_profile": recommended,
        "recommended_profile_meets_target": any(row["id"] == recommended and row["meets_token_target"] for row in tier_rows),
        "memory_warning": "FP32 AdamW floor includes parameters, gradients, and two optimizer moments; it excludes CUDA context, temporary tensors, allocator fragmentation, and most activation memory. Activation estimate is approximate, not a hardware guarantee.",
        "warning": "Token volume is only a rough compute/data planning signal. Data quality, training duration, hardware, and held-out evaluations still determine results."
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/pretrain.txt")
    parser.add_argument("--tiers", default="rus_model/tiers.json")
    parser.add_argument("--tokenizer", help="Optional existing tokenizer for exact token counts.")
    parser.add_argument("--output", default="evaluation/training-readiness.json")
    parser.add_argument("--tokens-per-parameter", type=float, default=10.0)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--context", type=int)
    parser.add_argument("--max-steps", type=int, default=15000)
    args = parser.parse_args()
    if args.tokens_per_parameter <= 0 or args.batch_size < 1 or args.max_steps < 1:
        raise SystemExit("tokens-per-parameter, batch-size, and max-steps must be positive.")
    source = Path(args.input)
    if not source.is_file():
        raise SystemExit(f"Pretraining corpus not found: {source}")
    tokenizer = ByteBPETokenizer.load(args.tokenizer) if args.tokenizer else None
    tiers = json.loads(Path(args.tiers).read_text(encoding="utf-8"))
    report = analyze(source.read_text(encoding="utf-8"), tiers, tokenizer,
                     args.tokens_per_parameter, args.batch_size, args.context, args.max_steps)
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Unique documents: {report['unique_documents']:,}; unique words: {report['unique_words']:,}")
    print(f"Pretraining tokens ({report['token_count_method']}): {report['pretraining_tokens']:,}")
    print(f"Conversation documents: {report['conversation_documents']:,}")
    selected = next(row for row in report["tier_assessments"] if row["id"] == report["recommended_profile"])
    print(f"Recommended profile: {report['recommended_profile']} "
          f"({'meets' if report['recommended_profile_meets_target'] else 'does not meet'} "
          f"the {args.tokens_per_parameter:g}:1 planning target)")
    print(f"Estimated FP32 AdamW parameter/optimizer floor: {selected['fp32_adamw_parameter_optimizer_floor_gib']:.2f} GiB")
    print(f"Rough activation estimate: {selected['rough_activation_estimate_gib']:.2f} GiB (not a GPU-memory guarantee)")
    print(f"Full report: {destination}")
    print(report["warning"])


if __name__ == "__main__":
    main()
