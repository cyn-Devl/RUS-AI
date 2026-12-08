"""Generate reproducible outputs for the held-out RUS capability benchmark.

This script records samples for human review. It deliberately does not invent an
automatic intelligence score: a reviewer must judge answers against each rubric.
"""
import argparse
import hashlib
import json
import random
from pathlib import Path

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer
from rus_model.chat import END_OF_TURN, build_prompt, extract_reply


def build_evaluation_prompt(user_prompt):
    """Format benchmark prompts exactly like the neural chat runtime."""
    return build_prompt([("user", user_prompt)])


def main():
    parser = argparse.ArgumentParser(description="Evaluate a RUS checkpoint with a fixed held-out benchmark.")
    parser.add_argument("--checkpoint", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer", default="checkpoints/tokenizer.json")
    parser.add_argument("--benchmark", default="rus_model/benchmark.json")
    parser.add_argument("--output", default="evaluation/rus-benchmark.jsonl")
    parser.add_argument("--tokens", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-k", type=int, default=30)
    parser.add_argument("--top-p", type=float, default=0.9)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    if not 1 <= args.tokens <= 500:
        raise SystemExit("tokens must be between 1 and 500.")

    checkpoint_path = Path(args.checkpoint)
    tokenizer_path = Path(args.tokenizer)
    benchmark_path = Path(args.benchmark)
    checkpoint_bytes = checkpoint_path.read_bytes()
    checkpoint_hash = hashlib.sha256(checkpoint_bytes).hexdigest()
    benchmark_hash = hashlib.sha256(benchmark_path.read_bytes()).hexdigest()
    items = json.loads(benchmark_path.read_text(encoding="utf-8"))

    device = "cuda" if torch.cuda.is_available() else "cpu"
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    if checkpoint.get("format_version") != 5 or checkpoint.get("architecture_version") != RUSModel.ARCHITECTURE_VERSION:
        raise SystemExit("Checkpoint architecture is incompatible with this RUS runtime; retrain with the current model code.")
    tokenizer = ByteBPETokenizer.load(tokenizer_path)
    config = checkpoint["config"]
    recorded_tokenizer_hash = checkpoint.get("tokenizer_sha256")
    if recorded_tokenizer_hash and recorded_tokenizer_hash != hashlib.sha256(tokenizer_path.read_bytes()).hexdigest():
        raise SystemExit("Tokenizer file hash does not match the checkpoint metadata.")
    if tokenizer.vocab_size != config["vocab_size"]:
        raise SystemExit("Tokenizer and checkpoint vocabulary sizes do not match.")

    model = RUSModel(**config).to(device)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for index, item in enumerate(items):
            prompt = build_evaluation_prompt(item["prompt"])
            random.seed(args.seed + index)
            torch.manual_seed(args.seed + index)
            encoded = torch.tensor([tokenizer.encode(prompt)], dtype=torch.long, device=device)
            generated = model.generate(
                encoded,
                max_new_tokens=args.tokens,
                temperature=args.temperature,
                top_k=args.top_k,
                top_p=args.top_p,
                stop_sequences=[tokenizer.encode(END_OF_TURN)],
            )[0]
            full_text = tokenizer.decode(generated.tolist())
            answer = full_text[len(prompt):] if full_text.startswith(prompt) else full_text
            answer = extract_reply(answer)
            record = {
                "id": item["id"],
                "category": item["category"],
                "prompt": prompt,
                "rubric": item["rubric"],
                "answer": answer.strip(),
                "human_score_0_to_4": None,
                "reviewer_notes": "",
                "checkpoint_sha256": checkpoint_hash,
                "tokenizer_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
                "tokenizer_version": 2,
                "pad_token_id": tokenizer.PAD_TOKEN_ID,
                "training_split_sha256": checkpoint.get("training_split_sha256"),
                "validation_split_sha256": checkpoint.get("validation_split_sha256"),
                "source_manifest_sha256": checkpoint.get("source_manifest_sha256"),
                "benchmark_sha256": benchmark_hash,
                "checkpoint_step": checkpoint.get("step"),
                "parameter_count": checkpoint.get("parameter_count"),
                "training_sequence_length": checkpoint.get("training_sequence_length"),
                "tokenizer_training_bytes": checkpoint.get("tokenizer_training_bytes"),
                "training_bytes": checkpoint.get("training_bytes"),
                "validation_bytes": checkpoint.get("validation_bytes"),
                "training_tokens": checkpoint.get("training_tokens"),
                "validation_tokens": checkpoint.get("validation_tokens"),
                "training_documents": checkpoint.get("training_documents"),
                "validation_documents": checkpoint.get("validation_documents"),
                "architecture": checkpoint.get("architecture", "RUS decoder-only Transformer"),
                "architecture_version": checkpoint.get("architecture_version"),
                "validation_loss": checkpoint.get("validation_loss"),
                "seed": args.seed + index,
                "decoding": {
                    "max_new_tokens": args.tokens,
                    "temperature": args.temperature,
                    "top_k": args.top_k,
                    "top_p": args.top_p,
                },
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Wrote {len(items)} reproducible benchmark answers to {output}")
    print("Human review is required. Scores are intentionally left blank; validation loss is not an intelligence score.")


if __name__ == "__main__":
    main()
