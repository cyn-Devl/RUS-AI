from rus_model.quality_gate import assess


def main():
    assert assess("Hello there. I can help explain ideas and answer questions.")[0]
    assert not assess("asdf qwer zxcv", minimum_words=4)[0]
    assert not assess("the the the the the the the the", minimum_words=4)[0]
    assert not assess("aaaaaaaaaaaa repeated letters")[0]
    print("RUS output quality-gate tests passed.")


if __name__ == "__main__":
    main()
