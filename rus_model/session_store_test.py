import json
import tempfile
from pathlib import Path

from rus_model.session_store import clear_history, load_history, save_history


def main():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "sessions" / "chat.json"
        history = [("user", "I am learning Python."), ("rus", "Great. What have you tried?")]
        assert load_history(path) == []
        save_history(path, history)
        assert load_history(path) == history
        stored = json.loads(path.read_text(encoding="utf-8"))
        assert stored[0]["role"] == "user"
        assert stored[0]["content"] == "I am learning Python."
        clear_history(path)
        assert load_history(path) == []

        path.write_text('{"not": "a list"}', encoding="utf-8")
        try:
            load_history(path)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid session data should be rejected.")

    print("RUS session tests passed: save, reload, clear, and invalid-data handling.")


if __name__ == "__main__":
    main()
