from rus_model.audit_corpus import audit_text


def main():
    text = (
        "User: Explain variables.\\nRUS: Variables store values for later use in a program.\\n\\n"
        "User: What is a loop?\\nRUS: A loop repeats instructions while a condition is true.\\n\\n"
        "User: Another question.\\nRUS: Short answer.\\n\\n"
        "User: Explain variables.\\nRUS: Variables store values for later use in a program."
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
    dirty = audit_text("User: hi\\x00\\ufffd\\nRUS: okay")
    assert dirty["nul_character_count"] == 1
    assert dirty["replacement_character_count"] == 1
    assert dirty["documents_without_assistant_response"] == 0
    print("RUS corpus-audit tests passed.")


if __name__ == "__main__":
    main()
