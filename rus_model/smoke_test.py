"""Fast checks for tokenizer, model shapes, and text generation."""
import tempfile
from pathlib import Path

import torch

from rus_model.model import RMSNorm, RUSModel
from rus_model.tokenizer import ByteBPETokenizer


def main():
    sample = "Hello RUS! Bonjour, 世界 🦀"
    tokenizer = ByteBPETokenizer.train((sample * 30).encode("utf-8"), vocab_size=300)
    encoded = tokenizer.encode(sample)
    assert encoded and min(encoded) > tokenizer.PAD_TOKEN_ID
    assert tokenizer.decode(encoded) == sample
    assert tokenizer.decode([tokenizer.PAD_TOKEN_ID] + encoded) == sample
    nul_encoded = tokenizer.encode("\x00")
    assert nul_encoded == [1]
    assert tokenizer.decode(nul_encoded) == "\x00"
    assert tokenizer.decode([tokenizer.PAD_TOKEN_ID, *nul_encoded]) == "\x00"

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "tokenizer.json"
        tokenizer.save(path)
        loaded = ByteBPETokenizer.load(path)
        assert loaded.decode(loaded.encode(sample)) == sample

    # Verify the actual default RUS Base architecture has grown beyond the
    # original 883K-parameter prototype while remaining shape-compatible.
    base_model = RUSModel()
    base_parameters = sum(parameter.numel() for parameter in base_model.parameters())
    assert base_model.context == 1024
    assert base_parameters > 6_000_000
    assert isinstance(base_model.final_norm, RMSNorm)
    assert all(hasattr(block.mlp, "up_gate") and hasattr(block.mlp, "down") for block in base_model.blocks)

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
    assert torch.all(generated[:, x.shape[1]:] != 0)

    # The memory-saving path must preserve gradients during training.
    checkpointed = RUSModel(
        vocab_size=tokenizer.vocab_size,
        width=32,
        layers=2,
        heads=4,
        context=64,
        dropout=0.0,
    )
    checkpointed.gradient_checkpointing = True
    checkpointed.train()
    _, checkpoint_loss = checkpointed(x, x)
    checkpoint_loss.backward()
    assert all(
        parameter.grad is not None and torch.isfinite(parameter.grad).all()
        for parameter in checkpointed.parameters()
        if parameter.requires_grad
    )

    # A supplied stop sequence must end generation immediately after its token.
    def force_token_one(tokens, targets=None):
        logits = torch.full(
            (tokens.size(0), tokens.size(1), model.vocab_size),
            float("-inf"), device=tokens.device,
        )
        logits[..., 1] = 0.0
        return logits, None

    model.forward = force_token_one
    stopped = model.generate(
        x, max_new_tokens=8, temperature=1.0, top_k=1,
        top_p=1.0, stop_sequences=[[1]],
    )
    assert stopped.shape[1] == x.shape[1] + 1
    assert int(stopped[0, -1]) == 1
    print(
        "RUS smoke tests passed: multilingual BPE round-trip, save/load, "
        f"expanded Base architecture ({base_parameters:,} parameters), "
        "forward pass, loss, generation, and gradient-checkpointed backward pass."
    )


if __name__ == "__main__":
    main()
