"""Offline tests for the Open English Wordnet 2025 XML importer."""
import xml.etree.ElementTree as ET

from rus_model.import_open_english_wordnet import (
    SOURCE_SHA256,
    parse_wordnet_xml,
)


def main():
    xml = """<LexicalResource>
      <Lexicon>
        <LexicalEntry id="entry-1">
          <Lemma writtenForm="bright" />
          <Sense id="sense-1" synset="synset-1" />
        </LexicalEntry>
        <LexicalEntry id="entry-2">
          <Lemma writtenForm="shine" />
          <Sense id="sense-2" synset="synset-1" />
        </LexicalEntry>
        <Synset id="synset-1" partOfSpeech="a">
          <Definition>A source of light or intelligence.</Definition>
          <Example>"a bright idea"</Example>
        </Synset>
        <Synset id="synset-2" partOfSpeech="n">
          <Definition>Another definition without a lexical entry.</Definition>
        </Synset>
      </Lexicon>
    </LexicalResource>"""
    examples = list(parse_wordnet_xml(ET.fromstring(xml)))
    assert len(examples) == 2
    assert examples[0].startswith("User: What does bright mean?\\nRUS:")
    assert "A source of light or intelligence." in examples[0]
    assert "a bright idea" in examples[0]
    assert any("What does shine mean?" in item for item in examples)
    assert all("<|end_of_turn|>" in item for item in examples)
    assert len(SOURCE_SHA256) == 64

    limited = list(parse_wordnet_xml(ET.fromstring(xml), max_examples=1))
    assert len(limited) == 1
    print("PASS: Open English Wordnet XML senses, definitions, examples, and limits.")


if __name__ == "__main__":
    main()
