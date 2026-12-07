"""Validate RUS family profiles before training or release."""
import json
from pathlib import Path


def main():
    path = Path("rus_model/tiers.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["status"] == "architecture_plan_not_trained"
    tiers = data["tiers"]
    assert [item["id"] for item in tiers] == ["rus-base", "rusaric", "russa", "brusruss"]
    assert len({item["id"] for item in tiers}) == len(tiers)
    previous = None
    for tier in tiers:
        assert tier["width"] > 0 and tier["layers"] > 0
        assert tier["heads"] > 0 and tier["width"] % tier["heads"] == 0
        assert tier["context"] >= 32 and tier["vocab_size"] >= 256
        assert tier["status"] in {"prototype", "planned"}
        if previous:
            assert tier["width"] > previous["width"]
            assert tier["layers"] > previous["layers"]
            assert tier["context"] > previous["context"]
            assert tier["vocab_size"] > previous["vocab_size"]
        previous = tier
    assert tiers[0]["status"] == "prototype"
    assert all(tier["status"] == "planned" for tier in tiers[1:])
    print("RUS tier profile checks passed. Planned tiers are correctly marked as untrained.")


if __name__ == "__main__":
    main()
