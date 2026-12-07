import argparse

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


def main():
    parser = argparse.ArgumentParser(description="Generate text with a trained RUS checkpoint.")
    parser.add_argument("--checkpoint", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer", default="checkpoints/tokenizer.json")
    parser.add_argument("--prompt", default="Hello, I am RUS.")
    parser.add_argument("--tokens", type=int, default=160)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--top-p", type=float, default=0.9)
    args = parser.parse_args()

    if args.tokens < 1 or args.tokens > 1000:
        raise SystemExit("tokens must be between 1 and 1000.")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    if checkpoint.get("format_version") != 4 or checkpoint.get("architecture_version") != RUSModel.ARCHITECTURE_VERSION:
        raise SystemExit("Checkpoint architecture is incompatible with this RUS runtime; retrain with the current model code.")
    tokenizer = ByteBPETokenizer.load(args.tokenizer)
    if tokenizer.vocab_size != checkpoint["config"]["vocab_size"]:
        raise SystemExit("Tokenizer and checkpoint vocabulary sizes do not match.")

    model = RUSModel(**checkpoint["config"]).to(device)
    model.load_state_dict(checkpoint["model"])
    model.eval()
    prompt = torch.tensor([tokenizer.encode(args.prompt)], dtype=torch.long, device=device)
    result = model.generate(
        prompt,
        max_new_tokens=args.tokens,
        temperature=args.temperature,
        top_k=args.top_k,
        top_p=args.top_p,
    )[0]
    print(tokenizer.decode(result.tolist()))


if __name__ == "__main__":
    main()
