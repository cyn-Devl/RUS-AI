"""A tiny deterministic test that verifies RUS weights can learn a pattern.

This is a training-mechanics test, not evidence of language understanding.
"""
import torch

from rus_model.model import RUSModel


def main():
    torch.manual_seed(7)
    torch.set_num_threads(1)

    vocab_size = 16
    context = 16
    model = RUSModel(
        vocab_size=vocab_size,
        width=32,
        layers=1,
        heads=4,
        context=context,
        dropout=0.0,
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01, weight_decay=0.0)

    # The same simple cyclic sequence is repeated across a small batch.
    pattern = torch.tensor(
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 1, 2],
        dtype=torch.long,
    )
    batch = pattern.unsqueeze(0).repeat(8, 1)
    inputs, targets = batch[:, :-1], batch[:, 1:]

    model.eval()
    with torch.no_grad():
        _, initial_loss = model(inputs, targets)
    model.train()

    for _ in range(80):
        _, loss = model(inputs, targets)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

    model.eval()
    with torch.no_grad():
        _, final_loss = model(inputs, targets)

    print(f"Pattern-learning loss: {initial_loss.item():.4f} -> {final_loss.item():.4f}")
    if not final_loss.item() < initial_loss.item() * 0.5:
        raise SystemExit("RUS failed the tiny pattern-learning smoke test.")
    print("Tiny pattern-learning smoke test passed.")


if __name__ == "__main__":
    main()
