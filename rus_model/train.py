import argparse
import math
import random
from pathlib import Path

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


def main():
    parser = argparse.ArgumentParser(description="Train RUS from random weights.")
    parser.add_argument("--data", default="data/train.txt")
    parser.add_argument("--steps", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--context", type=int, default=192)
    parser.add_argument("--vocab-size", type=int, default=512)
    parser.add_argument("--width", type=int, default=128)
    parser.add_argument("--layers", type=int, default=4)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=8)
    parser.add_argument("--output", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer-output", default="checkpoints/tokenizer.json")
    args = parser.parse_args()

    if args.steps < 1 or args.batch_size < 1 or args.context < 8:
        raise SystemExit("steps and batch-size must be positive; context must be at least 8.")
    if args.width % args.heads:
        raise SystemExit("width must be divisible by heads.")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    raw = Path(args.data).read_bytes()
    split = int(len(raw) * 0.9)
    train_raw, val_raw = raw[:split], raw[split:]
    if len(train_raw) < args.context + 2:
        raise SystemExit("Training corpus is too small for the selected context.")

    tokenizer = ByteBPETokenizer.train(train_raw, args.vocab_size)
    train_data = torch.tensor(tokenizer.encode_bytes(train_raw), dtype=torch.long)
    val_data = torch.tensor(tokenizer.encode_bytes(val_raw), dtype=torch.long)
    if len(train_data) < args.context + 2:
        raise SystemExit("Tokenized training corpus is too small.")
    if len(val_data) < args.context + 2:
        val_data = train_data

    device = "cuda" if torch.cuda.is_available() else "cpu"
    config = {
        "vocab_size": tokenizer.vocab_size,
        "width": args.width,
        "layers": args.layers,
        "heads": args.heads,
        "context": args.context,
    }
    model = RUSModel(**config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=0.01)
    print(f"Training from random initialization on {device}")
    print(f"Parameters: {sum(p.numel() for p in model.parameters()):,}")
    print(f"Tokenizer: {tokenizer.vocab_size} tokens | train: {len(train_data):,} | validation: {len(val_data):,}")

    def get_batch(source):
        starts = torch.randint(0, len(source) - args.context - 1, (args.batch_size,))
        x = torch.stack([source[i:i + args.context] for i in starts]).to(device)
        y = torch.stack([source[i + 1:i + args.context + 1] for i in starts]).to(device)
        return x, y

    @torch.no_grad()
    def evaluate():
        model.eval()
        losses = []
        for _ in range(args.eval_batches):
            x, y = get_batch(val_data)
            _, loss = model(x, y)
            losses.append(loss.item())
        model.train()
        return sum(losses) / len(losses)

    best_val = math.inf
    for step in range(1, args.steps + 1):
        model.train()
        x, y = get_batch(train_data)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step == 1 or step % args.eval_interval == 0 or step == args.steps:
            val_loss = evaluate()
            print(f"step {step}/{args.steps} | train {loss.item():.4f} | validation {val_loss:.4f}")
            if val_loss < best_val:
                best_val = val_loss
                output = Path(args.output)
                output.parent.mkdir(parents=True, exist_ok=True)
                cpu_state = {key: value.detach().cpu() for key, value in model.state_dict().items()}
                torch.save({
                    "model": cpu_state,
                    "config": config,
                    "step": step,
                    "validation_loss": best_val,
                    "seed": args.seed,
                }, output)
                tokenizer.save(args.tokenizer_output)
                print(f"Saved best checkpoint at step {step}")

    print(f"Best validation loss: {best_val:.4f}")
    print(f"Checkpoint: {args.output}")
    print(f"Tokenizer: {args.tokenizer_output}")


if __name__ == "__main__":
    main()
