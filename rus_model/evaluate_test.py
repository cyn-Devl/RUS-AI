"""Ensure benchmark inference uses the same role format as live neural chat."""
from rus_model.evaluate import build_evaluation_prompt


def main():
    prompt = build_evaluation_prompt("Why should I learn conditionals?")
    assert prompt == "User: Why should I learn conditionals?\\nRUS:"
    assert prompt.startswith("User:")
    assert prompt.endswith("RUS:")
    print("RUS evaluation prompt-format tests passed.")


if __name__ == "__main__":
    main()
