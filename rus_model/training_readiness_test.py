import contextlib
import io
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from rus_model.prepare_training_stages import main as prepare_stages_main, split_stages
from rus_model.training_readiness import analyze


def main():
    text = (
        "A dictionary defines a word.\n\n"
        "User: What is a variable?\nRUS: A variable stores a value.\n\n"
        "User: Why?\nRUS: It lets a program reuse information.\n\n"
        "User: unfinished question"
    )
    pretrain, chat, rejected = split_stages(text)
    assert len(pretrain) == 1
    assert len(chat) == 2
    assert len(rejected) == 1
    tiers = {"tiers": [
        {"id": "rus-base", "width": 256, "layers": 8, "heads": 8,
         "context": 1024, "vocab_size": 1024},
        {"id": "rus-200m", "width": 960, "layers": 17, "heads": 16,
         "context": 2048, "vocab_size": 10240, "estimated_parameters": 200005120},
    ]}
    report = analyze("\n\n".join(pretrain), tiers, ratio=1)
    assert report["pretraining_documents"] == 1
    assert report["conversation_documents"] == 0
    assert report["recommended_profile"] == "rus-base"
    assert report["unique_words"] >= 4
    assert report["tier_assessments"][0]["parameters"] > 0
    assert report["tier_assessments"][0]["fp32_adamw_parameter_optimizer_floor_gib"] > 0
    assert report["tier_assessments"][0]["rough_activation_estimate_gib"] > 0

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "prepared.txt"
        pretrain_path = root / "pretrain.txt"
        chat_path = root / "chat.txt"
        report_path = root / "stages.json"
        documents = [f"Plain English knowledge document number {i}." for i in range(10)]
        documents += [f"User: Question number {i}?\\nRUS: This is a complete answer for example {i}." for i in range(10)]
        source.write_text("\\n\\n".join(documents), encoding="utf-8")
        argv = ["prepare_training_stages", "--input", str(source),
                "--pretrain-output", str(pretrain_path), "--chat-output", str(chat_path),
                "--report", str(report_path)]
        with patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
            prepare_stages_main()
        assert len(pretrain_path.read_text(encoding="utf-8").split("\\n\\n")) == 10
        assert len(chat_path.read_text(encoding="utf-8").split("\\n\\n")) == 10
        saved_report = json.loads(report_path.read_text(encoding="utf-8"))
        assert saved_report["pretraining_documents"] == 10
        assert saved_report["conversation_documents"] == 10
    print("RUS training-stage and readiness tests passed.")


if __name__ == "__main__":
    main()
