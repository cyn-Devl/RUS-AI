"""Offline tests for approved-source preparation and cross-file deduplication."""
import contextlib
import csv
import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from rus_model.prepare_data import (
    END_OF_TURN,
    annotate_assistant_turns,
    main as prepare_main,
)


def main():
    dialogue = (
        "User: First question.\nRUS: First answer with two lines.\n"
        "More answer detail.\nUser: Second question.\nRUS: Second answer."
    )
    marked = annotate_assistant_turns(dialogue)
    assert marked.count(END_OF_TURN) == 2
    assert "More answer detail. " + END_OF_TURN + "\nUser:" in marked
    assert "Second answer. " + END_OF_TURN in marked
    assert annotate_assistant_turns(marked) == marked
    assert annotate_assistant_turns("A plain text document.") == "A plain text document."

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        raw = root / "raw"
        raw.mkdir()
        manifest = root / "sources.csv"
        output = root / "train.txt"

        (raw / "one.txt").write_text(
            "Shared example.\n\nUser: Hello.\nRUS: Hi there.\n", encoding="utf-8"
        )
        (raw / "two.txt").write_text(
            "Shared example.\n\nUnique example two.\n", encoding="utf-8"
        )
        (raw / "unapproved.txt").write_text(
            "This text must not enter training.", encoding="utf-8"
        )

        with manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["filename", "source", "license", "permission_confirmed"],
            )
            writer.writeheader()
            for filename in ("one.txt", "two.txt"):
                writer.writerow({
                    "filename": filename,
                    "source": f"Original test source {filename}",
                    "license": "Original test content",
                    "permission_confirmed": "yes",
                })

        args = [
            "prepare_data",
            "--input-dir", str(raw),
            "--manifest", str(manifest),
            "--output", str(output),
            "--min-bytes", "1",
        ]
        with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()):
            prepare_main()

        corpus = output.read_text(encoding="utf-8")
        assert corpus.count("Shared example.") == 1
        assert "Unique example two." in corpus
        assert "This text must not enter training." not in corpus
        assert corpus.count(END_OF_TURN) == 1

    print("RUS data preparation tests passed: permissions, deduplication, and assistant turn markers.")


if __name__ == "__main__":
    main()
