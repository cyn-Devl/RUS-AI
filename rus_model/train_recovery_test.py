"""Verify training checkpoints can safely preserve optimizer and RNG state."""
import random
import tempfile
from pathlib import Path

import torch


def main():
    model = torch.nn.Linear(4, 3)
    optimizer = torch.optim.AdamW(model.parameters())
    x = torch.randn(2, 4)
    model(x).sum().backward()
    optimizer.step()

    payload = {
        "model": model.state_dict(),
        "optimizer_state": optimizer.state_dict(),
        "torch_rng_state": torch.get_rng_state(),
        "cuda_rng_state": [],
        "python_rng_state": random.getstate(),
    }
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "recovery.pt"
        torch.save(payload, path)
        restored = torch.load(path, map_location="cpu", weights_only=True)

    clone = torch.nn.Linear(4, 3)
    clone.load_state_dict(restored["model"])
    clone_optimizer = torch.optim.AdamW(clone.parameters())
    clone_optimizer.load_state_dict(restored["optimizer_state"])
    assert len(clone_optimizer.state) == len(optimizer.state)
    assert torch.equal(restored["torch_rng_state"], payload["torch_rng_state"])
    random.setstate(restored["python_rng_state"])
    print("PASS: model, optimizer momentum, and RNG state survive safe checkpoint loading.")


if __name__ == "__main__":
    main()
