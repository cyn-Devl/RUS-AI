import time
import threading

import gradio as gr
import spaces
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = "Qwen/Qwen3-0.6B"
DEVICE = "cuda"
MAX_INPUT_TOKENS = 4096

print(f"Loading {MODEL_ID} tokenizer and CPU weights...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16,
    low_cpu_mem_usage=True,
)
model.eval()
model_lock = threading.Lock()
print("RUS Qwen engine is ready for ZeroGPU requests.")


@spaces.GPU(duration=120)
def generate(messages, max_tokens=384, temperature=0.7):
    if not isinstance(messages, list) or not messages:
        raise gr.Error("RUS must provide a non-empty messages list.")
    if len(messages) > 32:
        raise gr.Error("Too many conversation messages.")
    clean_messages = []
    for item in messages:
        if not isinstance(item, dict) or item.get("role") not in ("system", "user", "assistant"):
            raise gr.Error("Invalid chat message.")
        clean_messages.append({
            "role": item["role"],
            "content": str(item.get("content", ""))[:8000],
        })

    max_tokens = max(8, min(int(max_tokens), 512))
    temperature = max(0.05, min(float(temperature), 1.5))

    with model_lock:
        try:
            model.to(DEVICE)
            encoded = tokenizer.apply_chat_template(
                clean_messages,
                tokenize=True,
                add_generation_prompt=True,
                return_tensors="pt",
                return_dict=True,
                enable_thinking=False,
            )
            encoded = {key: value.to(DEVICE) for key, value in encoded.items()}
            prompt_tokens = int(encoded["input_ids"].shape[-1])
            if prompt_tokens > MAX_INPUT_TOKENS:
                raise gr.Error("Conversation is too long for this RUS model configuration.")

            with torch.inference_mode():
                output = model.generate(
                    **encoded,
                    max_new_tokens=max_tokens,
                    do_sample=True,
                    temperature=temperature,
                    top_p=0.8,
                    repetition_penalty=1.08,
                    pad_token_id=tokenizer.eos_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )
            generated = output[0, prompt_tokens:]
            reply = tokenizer.decode(generated, skip_special_tokens=True).strip()
            completion_tokens = int(generated.shape[-1])
            if not reply:
                raise gr.Error("Qwen returned an empty response.")
            return {
                "id": "chatcmpl-rus-qwen",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": MODEL_ID,
                "choices": [{
                    "index": 0,
                    "message": {"role": "assistant", "content": reply},
                    "finish_reason": "stop",
                }],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            }
        finally:
            if next(model.parameters()).device.type == "cuda":
                model.to("cpu")
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


demo = gr.Interface(
    fn=generate,
    inputs=[
        gr.JSON(label="RUS conversation messages"),
        gr.Slider(8, 512, value=384, step=8, label="Maximum response tokens"),
        gr.Slider(0.05, 1.5, value=0.7, step=0.05, label="Temperature"),
    ],
    outputs=gr.JSON(label="OpenAI-compatible RUS response"),
    api_name="chat",
    title="RUS Qwen Engine",
    description="Private inference engine for RUS. Qwen generates language; the RUS API owns identity, knowledge, memory and usage.",
)

demo.queue(default_concurrency_limit=1)
demo.launch()
