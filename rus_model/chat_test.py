from rus_model.chat import END_OF_TURN, build_prompt, extract_reply


def main():
    history = [
        ("user", "I am learning Python."),
        ("rus", "What have you practiced?"),
        ("user", "Variables and print statements.\nShow me a code example."),
    ]
    prompt = build_prompt(history)
    assert prompt.endswith("RUS:")
    assert "User: I am learning Python." in prompt
    assert "RUS: What have you practiced? " + END_OF_TURN in prompt
    assert "Variables and print statements.\nShow me a code example." in prompt
    assert prompt.index("Variables and print statements.") < prompt.rfind("RUS:")
    assert extract_reply("A variable stores a value. " + END_OF_TURN + "\nUser: What next?") == (
        "A variable stores a value."
    )
    assert extract_reply("A complete answer.\nUser: Another turn") == (
        "A complete answer."
    )
    assert extract_reply("  A complete answer.  ") == "A complete answer."
    print("RUS neural chat tests passed: role formatting, multi-turn context, formatting preservation, and end-of-turn stopping.")


if __name__ == "__main__":
    main()
