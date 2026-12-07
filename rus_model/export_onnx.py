"""Export a trained RUS checkpoint to ONNX and verify numerical parity."""
import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from torch import nn

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


class LogitsOnly(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, tokens):
        logits, _ = self.model(tokens)
        return logits


def main():
    parser = argparse.ArgumentParser(description="Export RUS to ONNX for mobile inference.")
    parser.add_argument("--checkpoint", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer", default="checkpoints/tokenizer.json")
    parser.add_argument("--output", default="artifacts/rus-model.onnx")
    parser.add_argument("--manifest", default="artifacts/rus-model.json")
    args = parser.parse_args()

    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    if checkpoint.get("format_version") != 4 or checkpoint.get("architecture_version") != RUSModel.ARCHITECTURE_VERSION:
        raise SystemExit("Checkpoint architecture is incompatible with this RUS runtime; retrain with the current model code.")
    tokenizer = ByteBPETokenizer.load(args.tokenizer)
    config = checkpoint["config"]
    if tokenizer.vocab_size != config["vocab_size"]:
        raise SystemExit("Tokenizer and checkpoint vocabulary sizes do not match.")

    model = RUSModel(**config).cpu().eval()
    model.load_state_dict(checkpoint["model"])
    wrapper = LogitsOnly(model).eval()

    sample_length = min(12, config["context"])
    sample = torch.arange(sample_length, dtype=torch.long).remainder(config["vocab_size"]).unsqueeze(0)
    output_path = Path(args.output)
    manifest_path = Path(args.manifest)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    with torch.no_grad():
        torch.onnx.export(
            wrapper,
            (sample,),
            str(output_path),
            input_names=["tokens"],
            output_names=["logits"],
            dynamic_axes={
                "tokens": {0: "batch", 1: "sequence"},
                "logits": {0: "batch", 1: "sequence"},
            },
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )

    graph = onnx.load(str(output_path))
    onnx.checker.check_model(graph)
    session = ort.InferenceSession(str(output_path), providers=["CPUExecutionProvider"])
    with torch.no_grad():
        expected = wrapper(sample).cpu().numpy()
    actual = session.run(["logits"], {"tokens": sample.numpy()})[0]
    max_error = float(np.max(np.abs(expected - actual)))
    if not np.allclose(expected, actual, rtol=1e-3, atol=1e-4):
        raise SystemExit(f"ONNX parity check failed; maximum absolute error: {max_error:.8g}")

    manifest = {
        "format_version": 2,
        "architecture_version": RUSModel.ARCHITECTURE_VERSION,
        "model_file": output_path.name,
        "model_family": "RUS RMSNorm + SwiGLU decoder-only Transformer",
        "checkpoint_step": int(checkpoint.get("step", 0)),
        "validation_loss": float(checkpoint.get("validation_loss", 0.0)),
        "vocab_size": int(config["vocab_size"]),
        "context": int(config["context"]),
        "width": int(config["width"]),
        "layers": int(config["layers"]),
        "heads": int(config["heads"]),
        "tokenizer_file": Path(args.tokenizer).name,
        "tokenizer_version": 2,
        "pad_token_id": int(tokenizer.PAD_TOKEN_ID),
        "verified_max_absolute_error": max_error,
        "runtime": "ONNX Runtime CPU",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"ONNX export passed: {output_path}")
    print(f"Numerical parity maximum absolute error: {max_error:.8g}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
