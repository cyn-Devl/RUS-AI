"""Offline tests for the Project Gutenberg Webster dictionary importer."""
from rus_model.import_websters_dictionary import (
    ATTRIBUTION,
    chunk_dictionary,
    extract_body,
)


def main():
    sample = """Project Gutenberg header
*** START OF THE PROJECT GUTENBERG EBOOK WEBSTER ***
Webster's Dictionary

A word is an example definition.
A second sentence gives more detail.

Another entry has a different meaning.
*** END OF THE PROJECT GUTENBERG EBOOK WEBSTER ***
Project Gutenberg footer
"""
    body = extract_body(sample)
    assert "A word is an example definition." in body
    assert "Another entry has a different meaning." in body
    assert "Project Gutenberg header" not in body
    assert "Project Gutenberg footer" not in body

    chunks = chunk_dictionary(body, max_chars=300)
    assert chunks
    assert all(len(chunk) <= 300 for chunk in chunks)
    assert "A word is an example definition." in "\n".join(chunks)

    try:
        chunk_dictionary(body, max_chars=100)
    except ValueError:
        pass
    else:
        raise AssertionError("small max_chars should be rejected")

    assert "public domain in the United States" in ATTRIBUTION
    print("PASS: Webster dictionary body extraction, chunking, and rights metadata.")


if __name__ == "__main__":
    main()
