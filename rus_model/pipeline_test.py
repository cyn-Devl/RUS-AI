"""Small end-to-end checks for RUS's training data split and checkpoint pipeline."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import torch

from rus_model.train import main as train_main, make_windows, split_documents
from rus_model.tokenizer import ByteBPETokenizer


def main():
    sections = [
        f"User: What is example number {index}?\nRUS: Example {index} explains a distinct idea with a clear answer and a useful detail."
        for index in range(24)
    ]
    raw = ("\n\n".join(sections) + "\n").encode("utf-8")

    train_text, val_text = split_documents(raw, seed=123, validation_fraction=0.2)
    train_sections = set(train_text.split("\n\n"))
    val_sections = set(val_text.split("\n\n"))
    assert train_sections.isdisjoint(val_sections)
    assert train_sections | val_sections == set(sections)

    tokenizer = ByteBPETokenizer.train(train_text.encode("utf-8"), vocab_size=300)
    train_windows = make_windows(tokenizer.encode(train_text), context=32)
    assert train_windows.ndim == 2 and train_windows.shape[1] == 33
    assert len(train_windows) > 2

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        data_path = root / "train.txt"
        checkpoint_path = root / "rus-test.pt"
        tokenizer_path = root / "tokenizer.json"
        data_path.write_bytes(raw)

        args = [
            "train",
            "--data", str(data_path),
            "--steps", "2",
            "--batch-size", "2",
            "--context", "32",
            "--vocab-size", "300",
            "--width", "32",
            "--layers", "1",
            "--heads", "4",
            "--warmup-steps", "1",
            "--eval-interval", "1",
            "--output", str(checkpoint_path),
            "--tokenizer-output", str(tokenizer_path),
        ]
        with patch.object(sys, "argv", args), contextlib.redirect_stdout(io.StringIO()):
            train_main()

        checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        saved_tokenizer = ByteBPETokenizer.load(tokenizer_path)
        assert checkpoint["format_version"] == 2
        assert checkpoint["step"] in (1, 2)
        assert checkpoint["validation_windows"] > 0
        assert saved_tokenizer.vocab_size == checkpoint["config"]["vocab_size"]

    print("RUS pipeline tests passed: deterministic held-out split, train-only tokenizer, windows, training, checkpoint, and tokenizer pairing.")


if __name__ == "__main__":
    main()
