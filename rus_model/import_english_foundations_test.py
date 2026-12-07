import csv
import tempfile
from pathlib import Path

from rus_model.import_english_foundations import END, LESSONS, build_examples, main


def main_test():
    examples = list(build_examples())
    assert len(examples) == len(LESSONS) * 2
    assert all(example.startswith("User: ") for example in examples)
    assert all("\nRUS: " in example and example.endswith(END) for example in examples)
    assert any("subject-verb agreement" in question.lower() and "subject-verb agreement" in answer.lower() for question, answer in LESSONS)
    assert any("context" in question.lower() for question, _ in LESSONS)

    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "raw" / "english.txt"
        manifest = Path(directory) / "sources.csv"
        import sys
        previous = sys.argv
        try:
            sys.argv = ["import_english_foundations", "--output", str(output), "--manifest", str(manifest)]
            main()
        finally:
            sys.argv = previous
        assert output.exists()
        with manifest.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        assert len(rows) == 1
        assert rows[0]["permission_confirmed"] == "yes"
        assert rows[0]["category"] == "english_language_learning"

    print("RUS English foundations tests passed.")


if __name__ == "__main__":
    main_test()
