"""Tests for safe extraction and chunking of OANC text."""
import tempfile
import zipfile
from pathlib import Path

from rus_model.import_oanc import (
    SOURCE_SHA256,
    chunk_document,
    clean_text,
    iter_archive_documents,
    is_primary_text_member,
)


def main():
    xml = b"<root><p>Hello there. This is an OANC sentence.</p><p>Another useful sentence follows.</p></root>"
    cleaned = clean_text(xml)
    assert "Hello there." in cleaned
    assert "Another useful sentence follows." in cleaned
    assert "\\n\\n" in cleaned, "XML paragraph boundaries should be preserved"

    long_text = " ".join(["This is a complete English sentence."] * 100)
    chunks = chunk_document(long_text, max_chars=120)
    assert len(chunks) > 1
    assert all(len(chunk) <= 120 for chunk in chunks)

    assert is_primary_text_member("OANC/spoken/example.xml")
    assert not is_primary_text_member("OANC/annotations/example.xml")
    assert not is_primary_text_member("OANC/graf/example.xml")
    assert len(SOURCE_SHA256) == 64

    with tempfile.TemporaryDirectory() as directory:
        archive_path = Path(directory) / "sample.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("OANC/spoken/sample.xml", xml)
            archive.writestr("OANC/annotations/ignore.xml", xml)
        documents = list(iter_archive_documents(archive_path))
        assert documents
        assert any("Hello there." in document for document in documents)

    print("PASS: OANC XML extraction, safe archive filtering, and text chunking.")


if __name__ == "__main__":
    main()
