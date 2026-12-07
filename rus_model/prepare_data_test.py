"""Offline tests for approved-source preparation and cross-file deduplication."""
import contextlib
import csv
import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from rus_model.prepare_data import main as prepare_main


def main():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        raw = root / "raw"
        raw.mkdir()
        manifest = root / "sources.csv"
        output = root / "train.txt"

        (raw / "one.txt").write_text(
            "Shared example.\n\nUnique example one.\n", encoding="utf-8"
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
        assert "Unique example one." in corpus
        assert "Unique example two." in corpus
        assert "This text must not enter training." not in corpus

    print("RUS data preparation tests passed: manifest permission checks and cross-file example deduplication.")


if __name__ == "__main__":
    main()
