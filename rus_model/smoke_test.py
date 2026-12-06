"""Fast checks for tokenizer, model shapes, and text generation."""
import tempfile
from pathlib import Path

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


def main():
    sample = "Hello RUS! Bonjour, 世界 🦀"
    tokenizer = ByteBPETokenizer.train((sample * 30).encode("utf-8"), vocab_size=300)
    encoded = tokenizer.encode(sample)
    assert tokenizer.decode(encoded) == sample

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "tokenizer.json"
        tokenizer.save(path)
        loaded = ByteBPETokenizer.load(path)
        assert loaded.decode(loaded.encode(sample)) == sample

    model = RUSModel(
        vocab_size=tokenizer.vocab_size,
        width=32,
        layers=2,
        heads=4,
        context=64,
        dropout=0.0,
    )
    x = torch.tensor([encoded[:16]], dtype=torch.long)
    logits, loss = model(x, x)
    assert logits.shape == (1, x.shape[1], tokenizer.vocab_size)
    assert torch.isfinite(loss)
    generated = model.generate(x, max_new_tokens=4, top_k=10)
    assert generated.shape[1] == x.shape[1] + 4
    print("RUS smoke tests passed: multilingual BPE round-trip, save/load, forward pass, loss, generation.")


if __name__ == "__main__":
    main()
