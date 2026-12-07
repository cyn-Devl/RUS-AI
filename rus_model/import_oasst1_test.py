"""Offline checks for conservative OASST1 filtering and conversation formatting."""
from rus_model.import_oasst1 import acceptable, conversation_paths, score_map


def message(message_id, parent_id, role, text, **overrides):
    item = {
        "message_id": message_id,
        "parent_id": parent_id,
        "role": role,
        "lang": "en",
        "text": text,
        "review_result": True,
        "deleted": False,
        "synthetic": False,
        "review_count": 3,
        "labels": {
            "spam": {"value": 0.0},
            "lang_mismatch": {"value": 0.0},
            "pii": {"value": 0.0},
            "not_appropriate": {"value": 0.0},
            "hate_speech": {"value": 0.0},
            "sexual_content": {"value": 0.0},
            "violence": {"value": 0.0},
        },
        "detoxify": {
            "toxicity": 0.0,
            "severe_toxicity": 0.0,
            "obscene": 0.0,
            "identity_attack": 0.0,
            "insult": 0.0,
            "threat": 0.0,
            "sexual_explicit": 0.0,
        },
    }
    item.update(overrides)
    return item


def main():
    root = message("u1", None, "prompter", "How do I organize a small project?")
    answer = message("a1", "u1", "assistant", "Start by defining one clear goal and a small first milestone.")
    followup = message("u2", "a1", "prompter", "How do I test that milestone?")
    second = message("a2", "u2", "assistant", "Choose a simple success condition and test it with a realistic example.")

    assert acceptable(root, 2)
    official_labels = {
        "name": ["spam", "lang_mismatch", "pii", "not_appropriate", "hate_speech", "sexual_content", "violence"],
        "value": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }
    assert score_map({"labels": official_labels})["pii"] == 0.0
    assert acceptable(message("official-schema", None, "prompter", "An official-format example.", labels=official_labels), 2)
    assert not acceptable(message("bad", None, "prompter", "An example question.", synthetic=True), 2)
    assert not acceptable(message("pii", None, "prompter", "An example question.", labels={"pii": {"value": 1.0}}), 2)
    assert not acceptable(message("missing-label", None, "prompter", "An example question.", labels={}), 2)
    assert not acceptable(message("missing-detoxify", None, "prompter", "An example question.", detoxify=None), 2)

    paths = conversation_paths([root, answer, followup, second], 2)
    assert len(paths) == 1
    assert paths[0].startswith("User: How do I organize a small project?\nRUS: Start by defining")
    assert "User: How do I test that milestone?" in paths[0]
    assert "RUS: Choose a simple success condition" in paths[0]
    assert paths[0].count("User:") == 2 and paths[0].count("RUS:") == 2

    # Two assistant branches share a root. Keep one longest path so the
    # common prefix cannot be split into separate train/validation examples.
    branch_root = message("bu", None, "prompter", "How should I test a feature?")
    branch_short = message("ba1", "bu", "assistant", "Try it once.")
    branch_followup = message("bu2", "ba1", "prompter", "What else?")
    branch_long = message("ba2", "bu2", "assistant", "Repeat it with edge cases and verify expected results.")
    branch_alt = message("ba3", "bu", "assistant", "Ask someone else to test it.")
    grouped = conversation_paths(
        [branch_root, branch_short, branch_followup, branch_long, branch_alt], 2
    )
    assert len(grouped) == 1
    assert "What else?" in grouped[0]
    assert "Ask someone else" not in grouped[0]

    print("OASST1 importer tests passed: quality filters, one longest path per conversation tree, and multi-turn formatting.")


if __name__ == "__main__":
    main()
