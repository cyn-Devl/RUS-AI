import argparse
from pathlib import Path
import torch
from rus_model.model import RUSModel, encode

def main():
    parser = argparse.ArgumentParser(description='Train the RUS model from random weights.')
    parser.add_argument('--data', default='data/train.txt')
    parser.add_argument('--steps', type=int, default=5000)
    parser.add_argument('--batch-size', type=int, default=32)
    parser.add_argument('--context', type=int, default=256)
    parser.add_argument('--learning-rate', type=float, default=3e-4)
    parser.add_argument('--output', default='checkpoints/rus-small.pt')
    args = parser.parse_args()

    text = Path(args.data).read_text(encoding='utf-8')
    data = torch.tensor(encode(text), dtype=torch.long)
    if len(data) < args.context + 2:
        raise SystemExit(f'Training text needs at least {args.context + 2} UTF-8 bytes; got {len(data)}.')
    split = int(len(data) * 0.9)
    train_data = data[:split]
    val_data = data[split:]
    if len(val_data) < args.context + 1:
        val_data = train_data

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = RUSModel(context=args.context).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate)
    print(f'Training from random initialization on {device}; parameters: {sum(p.numel() for p in model.parameters()):,}')

    def batch(source):
        starts = torch.randint(0, len(source) - args.context - 1, (args.batch_size,))
        x = torch.stack([source[i:i + args.context] for i in starts]).to(device)
        y = torch.stack([source[i + 1:i + args.context + 1] for i in starts]).to(device)
        return x, y

    for step in range(1, args.steps + 1):
        model.train()
        x, y = batch(train_data)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step == 1 or step % 100 == 0:
            model.eval()
            with torch.no_grad():
                vx, vy = batch(val_data)
                _, val_loss = model(vx, vy)
            print(f'step {step}/{args.steps} | train {loss.item():.4f} | validation {val_loss.item():.4f}')

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save({'model': model.cpu().state_dict(), 'config': {'context': args.context, 'width': 128, 'layers': 4, 'heads': 4}}, output)
    print(f'Saved checkpoint to {output}')

if __name__ == '__main__':
    main()
