"""Separate general language pretraining from assistant-response fine-tuning."""
import argparse
import json
import re
from pathlib import Path

ROLE = re.compile(r"(?m)^[ \t]*(User|RUS)\s*:", re.IGNORECASE)


def split_stages(text):
    pretrain, chat, rejected = [], [], []
    seen = set()
    for raw in re.split(r"\n\s*\n", text):
        document = raw.strip()
        if not document:
            continue
        key = " ".join(document.casefold().split())
        if key in seen:
            continue
        seen.add(key)
        roles = [match.group(1).lower() for match in ROLE.finditer(document)]
        if not roles:
            pretrain.append(document)
        elif "user" in roles and "rus" in roles:
            chat.append(document)
        else:
            rejected.append(document)
    return pretrain, chat, rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/train.txt")
    parser.add_argument("--pretrain-output", default="data/pretrain.txt")
    parser.add_argument("--chat-output", default="data/chat.txt")
    parser.add_argument("--report", default="evaluation/training-stages.json")
    args = parser.parse_args()
    source = Path(args.input)
    if not source.is_file():
        raise SystemExit(f"Prepared corpus not found: {source}")
    pretrain, chat, rejected = split_stages(source.read_text(encoding="utf-8"))
    if len(pretrain) < 10:
        raise SystemExit(f"Only {len(pretrain)} plain-text documents are available; training requires at least 10 for a held-out split.")
    if len(chat) < 10:
        raise SystemExit(f"Only {len(chat)} complete User/RUS dialogue documents are available; fine-tuning requires at least 10 for a held-out split.")
    for filename, documents in ((args.pretrain_output, pretrain), (args.chat_output, chat)):
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n\n".join(documents) + "\n", encoding="utf-8")
    report = {
        "pretraining_documents": len(pretrain),
        "pretraining_bytes": sum(len(x.encode("utf-8")) for x in pretrain),
        "conversation_documents": len(chat),
        "conversation_bytes": sum(len(x.encode("utf-8")) for x in chat),
        "rejected_incomplete_dialogue_documents": len(rejected),
        "pretraining_file": args.pretrain_output,
        "conversation_file": args.chat_output,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
