"""Small end-to-end checks for RUS's training data split and checkpoint pipeline."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import torch

from rus_model.model import RUSModel
from rus_model.chat import RUSChat
from rus_model.train import (
    main as train_main,
    assistant_target_mask,
    make_document_windows,
    make_document_windows_with_masks,
    resolve_window_context,
    sample_tokenizer_training_bytes,
    split_documents,
)
from rus_model.export_onnx import main as export_onnx_main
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

    tokenizer_sample = sample_tokenizer_training_bytes(train_text.split("\n\n"), 256)
    assert 256 >= len(tokenizer_sample) > 0
    tokenizer = ByteBPETokenizer.train(tokenizer_sample, vocab_size=300)
    assert resolve_window_context(
        train_text.split("\n\n"), val_text.split("\n\n"), tokenizer, 512
    ) <= 512
    train_windows = make_document_windows(
        train_text.split("\n\n"), tokenizer, context=16
    )
    assert train_windows.ndim == 2 and train_windows.shape[1] == 17
    assert len(train_windows) > 2

    dialogue = sections[0]
    dialogue_ids = tokenizer.encode(dialogue)
    dialogue_mask = assistant_target_mask(dialogue, tokenizer, dialogue_ids)
    assert len(dialogue_mask) == len(dialogue_ids)
    assert any(dialogue_mask) and not all(dialogue_mask)
    response_windows, response_masks = make_document_windows_with_masks(
        [dialogue], tokenizer, context=16
    )
    assert response_windows.shape == response_masks.shape
    assert len(response_windows) > 0
    assert torch.all(response_masks[:, 1:].sum(dim=1) > 0)
    plain_mask = assistant_target_mask("Plain educational text.", tokenizer)
    assert all(plain_mask)
    user_only_mask = assistant_target_mask("User: A prompt with no answer.", tokenizer)
    assert not any(user_only_mask)

    short_windows = make_document_windows(["Short example."], tokenizer, context=32)
    assert short_windows.shape == (1, 33)
    assert short_windows[0, -1].item() == 0
    short_model = RUSModel(vocab_size=tokenizer.vocab_size, width=32, layers=1, heads=4, context=32, dropout=0.0)
    _, short_loss = short_model(short_windows[:, :-1], short_windows[:, 1:])
    assert torch.isfinite(short_loss)
    # Adjacent windows inside one sufficiently long example overlap by 9 tokens.
    long_document = " ".join(f"unique_token_{index}" for index in range(100))
    overlap_windows = make_document_windows(
        [long_document], tokenizer, context=16
    )
    assert len(overlap_windows) > 1
    assert torch.equal(overlap_windows[0, 8:], overlap_windows[1, :9])
    assert torch.equal(overlap_windows[-1, -1], torch.tensor(tokenizer.encode(long_document)[-1]))

    # No window may contain tokens from two different examples.
    left_document = "".join(chr(0x400 + index) for index in range(100))
    right_document = "".join(chr(0x500 + index) for index in range(100))
    left_ids = set(tokenizer.encode(left_document))
    right_ids = set(tokenizer.encode(right_document))
    left_only = left_ids - right_ids
    right_only = right_ids - left_ids
    assert left_only and right_only
    boundary_windows = make_document_windows(
        [left_document, right_document], tokenizer, context=32
    )
    assert len(boundary_windows) > 0
    assert not any(
        any(token in left_only for token in row.tolist())
        and any(token in right_only for token in row.tolist())
        for row in boundary_windows
    )

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        data_path = root / "train.txt"
        data_path.write_bytes(raw)

        # A custom stride can be valid against the requested model context but
        # invalid after the trainer adapts its actual window to short examples.
        stride_args = [
            "train",
            "--data", str(data_path),
            "--steps", "1",
            "--batch-size", "1",
            "--context", "512",
            "--stride", "512",
            "--vocab-size", "300",
            "--width", "32",
            "--layers", "1",
            "--heads", "4",
            "--output", str(root / "should-not-exist.pt"),
            "--tokenizer-output", str(root / "should-not-exist.json"),
        ]
        with patch.object(sys, "argv", stride_args), contextlib.redirect_stdout(io.StringIO()):
            try:
                train_main()
            except SystemExit as error:
                assert "stride must be at most" in str(error)
            else:
                raise AssertionError("trainer accepted a stride larger than its adaptive context")

        checkpoint_path = root / "rus-test.pt"
        tokenizer_path = root / "tokenizer.json"
        data_path.write_bytes(raw)

        args = [
            "train",
            "--data", str(data_path),
            "--steps", "2",
            "--batch-size", "2",
            "--context", "16",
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
        assert checkpoint["format_version"] == 5
        assert checkpoint["architecture_version"] == RUSModel.ARCHITECTURE_VERSION
        assert checkpoint["step"] in (1, 2)
        assert checkpoint["parameter_count"] == sum(
            parameter.numel()
            for parameter in RUSModel(**checkpoint["config"]).parameters()
        )
        assert checkpoint["architecture"] == "RUS Base RMSNorm + SwiGLU decoder-only Transformer"
        assert 8 <= checkpoint["training_sequence_length"] <= checkpoint["config"]["context"]
        assert checkpoint["validation_windows"] > 0
        assert checkpoint["training_documents"] > 0
        assert checkpoint["validation_documents"] > 0
        assert saved_tokenizer.vocab_size == checkpoint["config"]["vocab_size"]
        assert checkpoint["training_split_sha256"]
        assert checkpoint["validation_split_sha256"]
        assert checkpoint["tokenizer_sha256"]
        assert checkpoint["corpus_sha256"]
        assert checkpoint["training_bytes"] > 0 and checkpoint["validation_bytes"] > 0
        assert checkpoint["training_target_tokens"] > 0
        assert checkpoint["validation_target_tokens"] > 0
        assert "assistant-response-only" in checkpoint["training_objective"]
        import hashlib
        assert checkpoint["tokenizer_sha256"] == hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()

        # Resume must preserve the learned weights and exact tokenizer pairing.
        resume_args = [
            "train",
            "--data", str(data_path),
            "--steps", "3",
            "--batch-size", "2",
            "--context", "16",
            "--vocab-size", "300",
            "--width", "32",
            "--layers", "1",
            "--heads", "4",
            "--warmup-steps", "1",
            "--eval-interval", "1",
            "--resume-checkpoint", str(checkpoint_path),
            "--output", str(checkpoint_path),
            "--tokenizer-output", str(tokenizer_path),
        ]
        with patch.object(sys, "argv", resume_args), contextlib.redirect_stdout(io.StringIO()):
            train_main()
        resumed = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        assert resumed["last_training_step"] == 3
        assert resumed["resumed_from_step"] == checkpoint["step"]
        assert resumed["step"] <= resumed["last_training_step"]
        assert resumed["tokenizer_sha256"] == checkpoint["tokenizer_sha256"]
        assert 0 < resumed["learning_rate"] <= checkpoint["learning_rate"]

        # A changed corpus must not reuse a validation-loss baseline from the
        # previous corpus. The weights and tokenizer remain compatible.
        changed_raw = raw + (
            "\\n\\nUser: What is a useful way to practice debugging?\\n"
            "RUS: Change one thing at a time, run a small test, and compare the result.\\n"
        ).encode("utf-8")
        data_path.write_bytes(changed_raw)
        changed_args = [
            "train",
            "--data", str(data_path),
            "--steps", "4",
            "--batch-size", "2",
            "--context", "16",
            "--vocab-size", "300",
            "--width", "32",
            "--layers", "1",
            "--heads", "4",
            "--warmup-steps", "1",
            "--eval-interval", "1",
            "--resume-checkpoint", str(checkpoint_path),
            "--output", str(checkpoint_path),
            "--tokenizer-output", str(tokenizer_path),
        ]
        with patch.object(sys, "argv", changed_args), contextlib.redirect_stdout(io.StringIO()):
            train_main()
        changed_checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        assert changed_checkpoint["corpus_sha256"] == hashlib.sha256(changed_raw).hexdigest()
        assert changed_checkpoint["last_training_step"] == 4

        # Exercise actual checkpoint loading and neural generation, then carry
        # the generated assistant turn into a follow-up request.
        neural_chat = RUSChat(checkpoint_path, tokenizer_path, device="cpu")
        first_answer = neural_chat.reply(
            [("user", "I am learning Python. What should I study next?")],
            max_new_tokens=4,
        )
        assert isinstance(first_answer, str)
        second_answer = neural_chat.reply(
            [
                ("user", "I am learning Python. What should I study next?"),
                ("rus", first_answer),
                ("user", "Why is that a useful next step?"),
            ],
            max_new_tokens=4,
        )
        assert isinstance(second_answer, str)

        onnx_path = root / "rus-test.onnx"
        manifest_path = root / "rus-test.json"
        export_args = [
            "export_onnx",
            "--checkpoint", str(checkpoint_path),
            "--tokenizer", str(tokenizer_path),
            "--output", str(onnx_path),
            "--manifest", str(manifest_path),
        ]
        with patch.object(sys, "argv", export_args), contextlib.redirect_stdout(io.StringIO()):
            export_onnx_main()
        assert onnx_path.is_file() and onnx_path.stat().st_size > 0
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["format_version"] == 2
        assert manifest["architecture_version"] == RUSModel.ARCHITECTURE_VERSION
        assert manifest["vocab_size"] == saved_tokenizer.vocab_size
        assert manifest["tokenizer_version"] == 2
        assert manifest["pad_token_id"] == saved_tokenizer.PAD_TOKEN_ID
        assert manifest["verified_max_absolute_error"] < 1e-3

    print("RUS pipeline tests passed: deterministic held-out split, train-only tokenizer, windows, training, checkpoint, tokenizer pairing, and ONNX parity.")


if __name__ == "__main__":
    main()
