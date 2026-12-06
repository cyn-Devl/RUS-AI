"""Generate a repeatable qualitative evaluation report for a RUS checkpoint.

This is a prompt suite, not an automatic correctness score. Review the answers
before claiming that a model has improved.
"""
import argparse
import json
import random
from pathlib import Path

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


PROMPTS = [
    "User: Explain the difference between a variable and a function in programming.\nRUS:",
    "User: Why must validation examples be kept separate from training examples?\nRUS:",
    "User: Give me a clear three-step plan for debugging a program that crashes.\nRUS:",
    "User: Rewrite this sentence clearly without changing its meaning: The team have finished their work yesterday.\nRUS:",
    "User: Explain photosynthesis to a beginner using a simple example.\nRUS:",
    "User: Give a balanced argument for and against homework.\nRUS:",
    "User: I want to build a small mobile app but do not know where to start. Help me plan the first milestone.\nRUS:",
    "User: What should you say when you cannot verify a current fact?\nRUS:",
    "User: Convert 3 hours into minutes and explain the calculation.\nRUS:",
    "User: Summarize this in one sentence: A library extended its opening hours. More students used the study rooms, but the library needed additional staff.\nRUS:",
    "User: Write a short original story about a curious robot learning to repair a radio.\nRUS:",
    "User: What is one useful question to ask before recommending a laptop to someone?\nRUS:",
]


def main():
    parser = argparse.ArgumentParser(description="Evaluate a RUS checkpoint with a fixed prompt suite.")
    parser.add_argument("--checkpoint", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer", default="checkpoints/tokenizer.json")
    parser.add_argument("--output", default="evaluation/rus-evaluation.txt")
    parser.add_argument("--tokens", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--top-k", type=int, default=30)
    parser.add_argument("--top-p", type=float, default=0.9)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    if not 1 <= args.tokens <= 500:
        raise SystemExit("tokens must be between 1 and 500.")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    tokenizer = ByteBPETokenizer.load(args.tokenizer)
    config = checkpoint["config"]
    if tokenizer.vocab_size != config["vocab_size"]:
        raise SystemExit("Tokenizer and checkpoint vocabulary sizes do not match.")

    model = RUSModel(**config).to(device)
    model.load_state_dict(checkpoint["model"])
    model.eval()

    sections = [
        f"RUS evaluation | checkpoint step: {checkpoint.get('step', 'unknown')} | "
        f"validation loss: {checkpoint.get('validation_loss', 'unknown')} | seed: {args.seed}",
        "Note: this is a repeatable qualitative sample, not an automatic correctness score.",
    ]
    for index, prompt in enumerate(PROMPTS):
        random.seed(args.seed + index)
        torch.manual_seed(args.seed + index)
        encoded = torch.tensor([tokenizer.encode(prompt)], dtype=torch.long, device=device)
        generated = model.generate(
            encoded,
            max_new_tokens=args.tokens,
            temperature=args.temperature,
            top_k=args.top_k,
            top_p=args.top_p,
        )[0]
        full_text = tokenizer.decode(generated.tolist())
        answer = full_text[len(prompt):] if full_text.startswith(prompt) else full_text
        sections.append(f"{index + 1}. {prompt}\n{answer.strip()}")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"Wrote {len(PROMPTS)} evaluation answers to {output}")


if __name__ == "__main__":
    main()
