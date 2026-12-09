from rus_model.quality_gate import assess, assess_conversation, missing_required_facts


def main():
    assert assess("Hello there. I can help explain ideas and answer questions.")[0]
    assert not assess("asdf qwer zxcv", minimum_words=4)[0]
    assert not assess("the the the the the the the the", minimum_words=4)[0]
    assert not assess("aaaaaaaaaaaa repeated letters")[0]
    reviewed_words = {"the", "sky", "is", "blue", "and", "weather", "nice", "today"}
    assert assess("The sky is blue and the weather is nice today.", vocabulary=reviewed_words)[0]
    assert not assess(
        "The sky is blorpt thoday adapprove and the weather is nice today.",
        vocabulary=reviewed_words,
    )[0]

    transcript = """You: I am learning Python.\nRUS: Start with input and conditionals because they build on variables.\nYou: Why should I learn conditionals?\nRUS: Conditionals let a program choose what to do based on whether a condition is true or false."""
    assert assess_conversation(transcript)[0]
    assert not assess_conversation("You: Hello.\nRUS: Only one answer here.")[0]
    assert not assess_conversation("You: Hello.\nRUS: asdf qwer zxcv.\nYou: Again.\nRUS: Another gibberish answer.")[0]
    assert not assess_conversation(
        "You: I am learning Python.\nRUS: The sky is blue and the weather is nice.\n"
        "You: Why should I learn conditionals?\nRUS: This is a useful idea for many reasons in life."
    )[0]

    assert missing_required_facts({
        "id": "RUS-009",
        "answer": "First subtract seven, then divide by four. The answer is x = 6."
    }) == []
    assert missing_required_facts({
        "id": "RUS-009",
        "answer": "First subtract seven, then divide by four. The answer is x = 8."
    }) == ["required fact 1"]
    assert missing_required_facts({
        "id": "RUS-056",
        "answer": "The legislative and executive branches share power."
    }) == ["required fact 3"]
    assert missing_required_facts({
        "id": "RUS-051",
        "answer": "Photosynthesis uses carbon dioxide and water to make sugar and release oxygen."
    }) == []

    assert missing_required_facts({
        "id": "RUS-061",
        "answer": "Learn input and conditionals next. They build on variables and print statements."
    }) == []
    assert missing_required_facts({
        "id": "RUS-062",
        "answer": "A topic sentence about teamwork can explain why communication matters. Add supporting details about listening and sharing information."
    }) == []
    print("RUS output quality-gate tests passed.")


if __name__ == "__main__":
    main()
