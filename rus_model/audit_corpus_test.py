import contextlib
import io
import tempfile
from pathlib import Path
from unittest.mock import patch

from rus_model.audit_corpus import audit_text, main as audit_main


def main():
    text = (
        "User: Explain variables.\nRUS: Variables store values for later use in a program.\n\n"
        "User: What is a loop?\nRUS: A loop repeats instructions while a condition is true.\n\n"
        "User: Another question.\nRUS: Short answer.\n\n"
        "User: Explain variables.\nRUS: Variables store values for later use in a program."
    )
    report = audit_text(text)
    assert report["documents"] == 4
    assert report["unique_documents"] == 3
    assert report["duplicate_documents"] == 1
    assert report["role_labeled_documents"] == 4
    assert report["assistant_turns"] == 4
    assert report["user_turns"] == 4
    assert report["assistant_response_count"] == 4
    assert report["short_assistant_responses_under_8_words"] == 1
    assert report["assistant_response_chars_max"] > report["assistant_response_chars_min"]
    assert report["printable_character_ratio"] == 1.0
    dirty = audit_text("User: hi\x00\ufffd\nRUS: okay")
    assert dirty["nul_character_count"] == 1
    assert dirty["replacement_character_count"] == 1
    assert dirty["documents_without_assistant_response"] == 0

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        corpus_path = root / "corpus.txt"
        report_path = root / "report.json"
        corpus_path.write_text(text, encoding="utf-8")
        args = [
            "audit_corpus", "--input", str(corpus_path), "--output", str(report_path),
            "--min-bytes", "1", "--min-documents", "3",
            "--min-assistant-turns", "4", "--min-unique-words", "10",
            "--max-duplicate-ratio", "0.30",
        ]
        with patch("sys.argv", args), contextlib.redirect_stdout(io.StringIO()):
            audit_main()
        failing_args = args[:-1] + ["0.10"]
        with patch("sys.argv", failing_args), contextlib.redirect_stdout(io.StringIO()):
            try:
                audit_main()
            except SystemExit as error:
                assert "Corpus readiness gate failed" in str(error)
            else:
                raise AssertionError("duplicate-heavy corpus should fail readiness gate")
    print("RUS corpus-audit tests passed.")


if __name__ == "__main__":
    main()
