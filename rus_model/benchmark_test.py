"""Validate the fixed held-out RUS capability benchmark."""
import json
from pathlib import Path

REQUIRED = {
    "english", "reasoning", "math", "conversation", "instruction_following",
    "writing", "coding", "uncertainty", "safety", "privacy",
    "self_correction", "multi_step", "science", "multilingual", "summarization",
    "coding_debugging", "data_reasoning", "explanation", "planning",
    "algebra", "science_biology", "science_chemistry", "science_physics", "earth_science",
    "history", "civics", "social_studies", "economics", "jag_career_readiness", "career_readiness",
    "structured_output", "fact_checking", "multi_turn_conversation",
}


def main():
    path = Path("rus_model/benchmark.json")
    items = json.loads(path.read_text(encoding="utf-8"))
    assert len(items) >= 48, "Benchmark must cover at least 48 held-out prompts."
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids)), "Benchmark IDs must be unique."
    categories = {item["category"] for item in items}
    assert REQUIRED <= categories, f"Missing categories: {sorted(REQUIRED - categories)}"
    for item in items:
        assert item["prompt"].strip()
        assert item["rubric"].strip()
    print(f"RUS benchmark validated: {len(items)} held-out prompts across {len(categories)} categories.")


if __name__ == "__main__":
    main()
