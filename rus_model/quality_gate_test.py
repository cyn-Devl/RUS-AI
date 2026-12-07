from rus_model.quality_gate import assess, missing_required_facts


def main():
    assert assess("Hello there. I can help explain ideas and answer questions.")[0]
    assert not assess("asdf qwer zxcv", minimum_words=4)[0]
    assert not assess("the the the the the the the the", minimum_words=4)[0]
    assert not assess("aaaaaaaaaaaa repeated letters")[0]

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
    print("RUS output quality-gate tests passed.")


if __name__ == "__main__":
    main()
