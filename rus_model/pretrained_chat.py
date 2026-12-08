"""Local pretrained-language backend for RUS.

This runs model weights locally; it does not call a hosted chat API. The small
from-scratch RUS Base remains available as a separate experimental backend.
"""
import argparse

import torch

from rus_model.session_store import clear_history, load_history, save_history

DEFAULT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
SYSTEM_PROMPT = (
    "You are RUS, a helpful, friendly assistant. "
    "Understand the user's ordinary English, answer directly in clear, "
    "grammatical English, explain concepts simply when useful, and keep track "
    "of the conversation. If you are unsure, say so instead of inventing facts. "
    "Do not repeat the user's question unless needed."
)


class RUSPretrainedChat:
    """Run a local instruction-tuned model behind the RUS conversation interface."""

    def __init__(self, model_name=DEFAULT_MODEL, device=None):
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "Install the optional local inference dependencies with: "
                "python -m pip install -r requirements-inference.txt"
            ) from exc

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=dtype,
            low_cpu_mem_usage=True,
        ).to(self.device)
        self.model.eval()

    @torch.inference_mode()
    def reply(self, history, max_new_tokens=180, temperature=0.7):
        if not history or history[-1][0] != "user":
            raise ValueError("Conversation history must end with a user message.")
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(
            {"role": role, "content": str(text).strip()}
            for role, text in history
            if role in {"user", "assistant"}
        )
        # The existing RUS store labels assistant turns as "rus".
        messages = [
            {"role": "assistant" if item["role"] == "rus" else item["role"],
             "content": item["content"]}
            for item in messages
        ]
        prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        generation_options = {
            "max_new_tokens": max_new_tokens,
            "do_sample": temperature > 0,
            "top_p": 0.9,
            "repetition_penalty": 1.08,
            "pad_token_id": self.tokenizer.eos_token_id,
            "eos_token_id": self.tokenizer.eos_token_id,
        }
        if temperature > 0:
            generation_options["temperature"] = temperature
        output = self.model.generate(**inputs, **generation_options)
        generated = output[0, inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(generated, skip_special_tokens=True).strip()


def main():
    parser = argparse.ArgumentParser(
        description="Chat with RUS using a locally downloaded instruction model."
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--max-new-tokens", type=int, default=180)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--session-file", default="sessions/rus-pretrained.json")
    parser.add_argument("--once")
    parser.add_argument("--conversation", nargs="+")
    args = parser.parse_args()
    if args.once is not None and args.conversation is not None:
        parser.error("Use either --once or --conversation, not both.")

    chat = RUSPretrainedChat(args.model)
    history = []
    if args.once is not None:
        history.append(("user", args.once))
        print("RUS: " + chat.reply(history, args.max_new_tokens, args.temperature))
        return
    if args.conversation is not None:
        for message in args.conversation:
            history.append(("user", message))
            answer = chat.reply(history, args.max_new_tokens, args.temperature)
            history.append(("rus", answer))
            print("You: " + message)
            print("RUS: " + answer)
        return

    session_path = args.session_file
    history = load_history(session_path)
    print(f"RUS local chat. Loaded {len(history)} saved messages. Type /exit or /reset.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.lower() in {"/exit", "/quit"}:
            if history:
                save_history(session_path, history)
            break
        if message.lower() == "/reset":
            history.clear()
            clear_history(session_path)
            print("RUS: Conversation memory cleared.")
            continue
        if not message:
            continue
        history.append(("user", message))
        answer = chat.reply(history, args.max_new_tokens, args.temperature)
        history.append(("rus", answer))
        print("RUS: " + answer)
        save_history(session_path, history)


if __name__ == "__main__":
    main()
