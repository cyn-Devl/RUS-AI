"""Offline tests for the WordNet lexical-data importer."""
from rus_model.import_wordnet import parse_data_line


def main():
    parsed = parse_data_line(
        "00001740 03 n 01 entity 0 001 @ 00001930 n 0000 | "
        "that which is perceived or known to have its own distinct existence"
    )
    assert parsed is not None
    lemmas, gloss = parsed
    assert lemmas == ["entity"]
    assert "distinct existence" in gloss

    parsed = parse_data_line(
        "00002098 03 n 02 physical_entity 0 object 0 000 | "
        "an entity that has physical existence"
    )
    assert parsed is not None
    assert parsed[0] == ["physical entity", "object"]
    assert parse_data_line("  header line without a gloss") is None
    assert parse_data_line("00001740 malformed |") is None
    print("RUS WordNet importer tests passed.")


if __name__ == "__main__":
    main()
