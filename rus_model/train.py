"""Train a compact RUS Transformer from scratch or continue a compatible checkpoint."""
import argparse
import hashlib
import math
import random
import re
from pathlib import Path

import torch

from rus_model.model import RUSModel
from rus_model.tokenizer import ByteBPETokenizer


def extract_documents(raw: bytes):
    """Read independent blank-line-delimited examples without joining their boundaries."""
    text = raw.decode("utf-8")
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def split_documents(raw: bytes, seed: int, validation_fraction: float):
    """Split independent conversation/example blocks before tokenizer training."""
    sections = extract_documents(raw)
    if len(sections) < 10:
        raise SystemExit(
            f"Need at least 10 non-empty text sections for a useful held-out split; found {len(sections)}."
        )
    rng = random.Random(seed)
    rng.shuffle(sections)
    validation_count = max(1, round(len(sections) * validation_fraction))
    validation_sections = sections[:validation_count]
    training_sections = sections[validation_count:]
    return "\n\n".join(training_sections), "\n\n".join(validation_sections)


def sample_tokenizer_training_bytes(documents, max_bytes):
    """Sample bytes across many shuffled training documents for affordable BPE fitting."""
    if max_bytes < 256:
        raise ValueError("tokenizer sample limit must be at least 256 bytes")
    selected = documents[:min(len(documents), 1000)]
    if not selected:
        raise ValueError("no training documents are available for tokenizer fitting")
    budget_per_document = max(1, max_bytes // len(selected))
    pieces = [document.encode("utf-8")[:budget_per_document] for document in selected]
    sample = b"\n\n".join(piece for piece in pieces if piece)
    if len(sample) > max_bytes:
        sample = sample[:max_bytes]
    return sample


def make_windows(token_ids, context, stride=None):
    """Create overlapping next-token windows without discarding the sequence tail."""
    width = context + 1
    if stride is None:
        stride = max(1, context // 2)
    if stride < 1 or stride > width:
        raise ValueError(f"stride must be between 1 and {width}.")
    if len(token_ids) < 2:
        return torch.empty((0, width), dtype=torch.long)
    if len(token_ids) < width:
        # Right-pad short examples so they still contribute useful next-token
        # targets. RUSModel ignores pad ID 0 in its loss.
        padded = list(token_ids) + [0] * (width - len(token_ids))
        return torch.tensor([padded], dtype=torch.long)
    starts = list(range(0, len(token_ids) - width + 1, stride))
    final_start = len(token_ids) - width
    if starts[-1] != final_start:
        starts.append(final_start)
    windows = [token_ids[start:start + width] for start in starts]
    return torch.tensor(windows, dtype=torch.long)


def make_document_windows(documents, tokenizer, context, stride=None):
    """Build windows per conversation so training never joins unrelated examples."""
    batches = [
        make_windows(tokenizer.encode(document), context, stride)
        for document in documents
    ]
    batches = [batch for batch in batches if len(batch)]
    if not batches:
        return torch.empty((0, context + 1), dtype=torch.long)
    return torch.cat(batches, dim=0)


def assistant_target_mask(document, tokenizer, token_ids=None):
    """Mask prompt tokens so role-labeled dialogue trains RUS on its own answers."""
    token_ids = token_ids if token_ids is not None else tokenizer.encode(document)
    role_lines = list(re.finditer(r"(?m)^[ \t]*(User|RUS)\s*:", document, flags=re.IGNORECASE))
    spans = []
    for index, match in enumerate(role_lines):
        if match.group(1).lower() != "rus":
            continue
        end_char = role_lines[index + 1].start() if index + 1 < len(role_lines) else len(document)
        start_char = match.end()
        while start_char < end_char and document[start_char] in " \t":
            start_char += 1
        start_byte = len(document[:start_char].encode("utf-8"))
        end_byte = len(document[:end_char].encode("utf-8"))
        if end_byte > start_byte:
            spans.append((start_byte, end_byte))

    # Unlabeled educational/writing examples remain fully trained. A user-only
    # dialogue is context without an assistant target and must not train the model.
    if not role_lines:
        return [True] * len(token_ids)
    if not spans:
        return [False] * len(token_ids)

    mask = []
    byte_offset = 0
    for token_id in token_ids:
        piece_length = len(tokenizer.vocab[int(token_id)])
        token_start = byte_offset
        token_end = token_start + piece_length
        mask.append(any(
            token_start >= span_start and token_end <= span_end
            for span_start, span_end in spans
        ))
        byte_offset = token_end
    return mask


def make_document_windows_with_masks(documents, tokenizer, context, stride=None):
    """Return token windows and aligned masks; only assistant answer targets are learned."""
    token_batches = []
    mask_batches = []
    for document in documents:
        token_ids = tokenizer.encode(document)
        target_mask = assistant_target_mask(document, tokenizer, token_ids)
        tokens = make_windows(token_ids, context, stride)
        masks = make_windows([int(value) for value in target_mask], context, stride)
        if not len(tokens):
            continue
        # A window with no assistant target contributes no useful response loss.
        keep = masks[:, 1:].sum(dim=1).gt(0)
        if keep.any():
            token_batches.append(tokens[keep])
            mask_batches.append(masks[keep])
    if not token_batches:
        empty = torch.empty((0, context + 1), dtype=torch.long)
        return empty, empty.clone()
    return torch.cat(token_batches, dim=0), torch.cat(mask_batches, dim=0)


def resolve_window_context(train_documents, validation_documents, tokenizer, requested_context):
    """Use the largest shared context supported by at least one train and validation example."""
    train_max = max((len(tokenizer.encode(doc)) for doc in train_documents), default=0)
    validation_max = max((len(tokenizer.encode(doc)) for doc in validation_documents), default=0)
    effective = min(requested_context, train_max - 1, validation_max - 1)
    if effective < 8:
        raise SystemExit(
            "Training or validation examples are too short for an 8-token window. "
            "Add longer reviewed examples before training."
        )
    return effective


def main():
    parser = argparse.ArgumentParser(description="Train RUS from random weights.")
    parser.add_argument("--data", default="data/train.txt")
    parser.add_argument("--profile", choices=("rus-base", "rusaric", "rus-200m"), default="rus-base", help="Choose the original Base architecture or the larger RUSaric research architecture. RUSaric starts a separate model from random weights.")
    parser.add_argument("--manifest", default="data/sources.csv", help="Optional source manifest to fingerprint in the checkpoint.")
    parser.add_argument("--steps", type=int, default=500)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--context", type=int, default=1024)
    parser.add_argument("--stride", type=int, default=None, help="Token step between windows; defaults to half the context for overlap.")
    parser.add_argument("--vocab-size", type=int, default=1024)
    parser.add_argument("--tokenizer-bytes", type=int, default=150000, help="Maximum diverse training bytes used to fit BPE merges.")
    parser.add_argument("--width", type=int, default=256)
    parser.add_argument("--layers", type=int, default=8)
    parser.add_argument("--heads", type=int, default=8)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--min-learning-rate-ratio", type=float, default=0.1)
    parser.add_argument("--warmup-steps", type=int, default=50)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--progress-interval", type=int, default=10, help="Print live progress every N steps without validation.")
    parser.add_argument("--output", default="checkpoints/rus-small.pt")
    parser.add_argument("--tokenizer-output", default="checkpoints/tokenizer.json")
    parser.add_argument("--resume-checkpoint", help="Continue training from a compatible checkpoint while reusing its paired tokenizer at --tokenizer-output.")
    args = parser.parse_args()

    if args.steps < 1 or args.batch_size < 1 or args.context < 8 or args.progress_interval < 1 or args.eval_interval < 1:
        raise SystemExit("steps and batch-size must be positive; context must be at least 8.")
    if args.stride is not None and not 1 <= args.stride <= args.context + 1:
        raise SystemExit("stride must be between 1 and context + 1.")
    if args.tokenizer_bytes < 256:
        raise SystemExit("tokenizer-bytes must be at least 256.")
    if args.width < 16 or args.layers < 1 or args.heads < 1:
        raise SystemExit("width must be at least 16; layers and heads must be positive.")
    if args.width % args.heads:
        raise SystemExit("width must be divisible by heads.")
    if args.profile == "rus-200m":
        if args.resume_checkpoint:
            raise SystemExit(
                "RUS 200M is a separately initialized model and cannot resume "
                "a smaller-tier checkpoint. Use its dedicated checkpoint path."
            )
        args.width = 1024
        args.layers = 15
        args.heads = 16
        args.context = 2048
        args.vocab_size = 8192
        args.tokenizer_bytes = max(args.tokenizer_bytes, 2_000_000)
        args.batch_size = 1
        args.learning_rate = min(args.learning_rate, 1e-4)
        if args.output == "checkpoints/rus-small.pt":
            args.output = "checkpoints/rus-200m.pt"
        if args.tokenizer_output == "checkpoints/tokenizer.json":
            args.tokenizer_output = "checkpoints/tokenizer-rus-200m.json"
    if args.profile == "rusaric":
        if args.resume_checkpoint:
            raise SystemExit(
                "RUSaric is a larger, separately initialized model and cannot resume "
                "a RUS Base checkpoint. Keep the Base checkpoint and start RUSaric "
                "with its own output and tokenizer files."
            )
        # First planned scale-up: 320-wide, 10-layer model with a larger
        # vocabulary and context. It remains the same RUS architecture family.
        args.width = 320
        args.layers = 10
        args.heads = 10
        args.context = 1536
        args.vocab_size = 2048
        args.tokenizer_bytes = max(args.tokenizer_bytes, 300000)
        if args.output == "checkpoints/rus-small.pt":
            args.output = "checkpoints/rusaric.pt"
        if args.tokenizer_output == "checkpoints/tokenizer.json":
            args.tokenizer_output = "checkpoints/tokenizer-rusaric.json"
    if not 0.05 <= args.validation_fraction <= 0.3:
        raise SystemExit("validation-fraction must be between 0.05 and 0.30.")
    if not 0.0 <= args.dropout < 1.0:
        raise SystemExit("dropout must be in [0, 1).")
    if not 0.0 < args.min_learning_rate_ratio <= 1.0:
        raise SystemExit("min-learning-rate-ratio must be in (0, 1].")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    print("Loading and splitting training documents...", flush=True)
    raw = Path(args.data).read_bytes()
    train_text, val_text = split_documents(raw, args.seed, args.validation_fraction)
    print(f"Loaded {len(raw):,} corpus bytes; fitting tokenizer...", flush=True)
    train_documents = extract_documents(train_text.encode("utf-8"))
    val_documents = extract_documents(val_text.encode("utf-8"))
    train_raw = train_text.encode("utf-8")
    val_raw = val_text.encode("utf-8")

    # Fit only on training examples. Window each example separately so no
    # sequence can cross from one conversation into an unrelated conversation.
    resume_checkpoint = None
    tokenizer_output = Path(args.tokenizer_output)
    if args.resume_checkpoint:
        resume_checkpoint = torch.load(args.resume_checkpoint, map_location="cpu", weights_only=True)
        if resume_checkpoint.get("format_version") != 5 or resume_checkpoint.get("architecture_version") != RUSModel.ARCHITECTURE_VERSION:
            raise SystemExit("Resume checkpoint is incompatible with the current RUS architecture.")
        if not tokenizer_output.is_file():
            raise SystemExit(f"Resume requires the paired tokenizer file: {tokenizer_output}")
        tokenizer_bytes = tokenizer_output.read_bytes()
        if hashlib.sha256(tokenizer_bytes).hexdigest() != resume_checkpoint.get("tokenizer_sha256"):
            raise SystemExit("Resume tokenizer does not match the selected checkpoint.")
        tokenizer = ByteBPETokenizer.load(tokenizer_output)
        if tokenizer.vocab_size != resume_checkpoint["config"]["vocab_size"]:
            raise SystemExit("Resume tokenizer vocabulary does not match the checkpoint.")
        if args.context != resume_checkpoint["config"]["context"]:
            raise SystemExit("Resume context must match the checkpoint's model context.")
        if args.steps <= int(resume_checkpoint.get("step", 0)):
            raise SystemExit("For resume, --steps must be greater than the checkpoint's saved step.")
        tokenizer_training_bytes = int(resume_checkpoint.get("tokenizer_training_bytes", 0))
        print(f"Resuming weights from step {resume_checkpoint['step']} with the original tokenizer.", flush=True)
    else:
        tokenizer_sample = sample_tokenizer_training_bytes(train_documents, args.tokenizer_bytes)
        tokenizer_training_bytes = len(tokenizer_sample)
        tokenizer = ByteBPETokenizer.train(tokenizer_sample, args.vocab_size)
    print("Tokenizer ready; encoding documents...", flush=True)
    training_sequence_length = resolve_window_context(
        train_documents, val_documents, tokenizer, args.context
    )
    if args.stride is not None and args.stride > training_sequence_length + 1:
        raise SystemExit(
            f"stride must be at most {training_sequence_length + 1} for the "
            f"available training sequence length ({training_sequence_length})."
        )
    print(f"Building response-training windows (context {training_sequence_length})...", flush=True)
    train_windows, train_masks = make_document_windows_with_masks(
        train_documents, tokenizer, training_sequence_length, args.stride
    )
    val_windows, val_masks = make_document_windows_with_masks(
        val_documents, tokenizer, training_sequence_length, args.stride
    )
    print(f"Prepared {len(train_windows):,} training windows and {len(val_windows):,} validation windows; initializing model...", flush=True)

    if len(train_windows) < args.batch_size:
        raise SystemExit(
            f"Only {len(train_windows)} training windows are available; "
            "add more approved text or reduce context/batch-size."
        )
    if len(val_windows) < 1:
        raise SystemExit(
            "The held-out validation sections are too short for one context window. "
            "Add more approved text or reduce context."
        )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    if resume_checkpoint is not None:
        config = dict(resume_checkpoint["config"])
        if (args.width, args.layers, args.heads) != (config["width"], config["layers"], config["heads"]):
            raise SystemExit("Resume width, layers, and heads must match the checkpoint architecture.")
    else:
        config = {
            "vocab_size": tokenizer.vocab_size,
            "width": args.width,
            "layers": args.layers,
            "heads": args.heads,
            "context": args.context,
            "dropout": args.dropout,
        }
    model = RUSModel(**config).to(device)
    model.gradient_checkpointing = args.profile == "rus-200m"
    if resume_checkpoint is not None:
        model.load_state_dict(resume_checkpoint["model"])
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.learning_rate, weight_decay=0.1, betas=(0.9, 0.95)
    )
    optimizer_restored = False
    if resume_checkpoint is not None and "optimizer_state" in resume_checkpoint:
        try:
            optimizer.load_state_dict(resume_checkpoint["optimizer_state"])
            optimizer_restored = True
            print("Restored optimizer momentum from checkpoint.", flush=True)
        except (KeyError, ValueError, RuntimeError) as error:
            print(f"Optimizer state could not be restored ({error}); continuing with fresh optimizer state.", flush=True)
    if resume_checkpoint is not None and "torch_rng_state" in resume_checkpoint:
        try:
            torch.set_rng_state(resume_checkpoint["torch_rng_state"].cpu())
            if torch.cuda.is_available() and "cuda_rng_state" in resume_checkpoint:
                torch.cuda.set_rng_state_all(resume_checkpoint["cuda_rng_state"])
            if "python_rng_state" in resume_checkpoint:
                random.setstate(resume_checkpoint["python_rng_state"])
            print("Restored training random-number states.", flush=True)
        except (TypeError, ValueError, RuntimeError):
            print("Older or incompatible RNG state; using newly seeded random states.", flush=True)
    warmup_steps = min(args.warmup_steps, max(1, args.steps // 5))
    print(
        f"Training {'from saved weights' if resume_checkpoint is not None else 'from random initialization'} on {device}",
        flush=True,
    )
    print(f"Parameters: {sum(p.numel() for p in model.parameters()):,}")
    if model.gradient_checkpointing:
        print("Gradient checkpointing: enabled (lower activation memory, slower training)", flush=True)
    print(
        f"Tokenizer: {tokenizer.vocab_size} tokens | "
        f"train windows: {len(train_windows):,} | validation windows: {len(val_windows):,} | "
        f"window context: {training_sequence_length} / model context: {args.context} | "
        f"stride: {args.stride or max(1, training_sequence_length // 2)}", flush=True
    )
    print(
        f"Examples: {len(train_documents):,} training / {len(val_documents):,} validation | "
        f"assistant targets: {int(train_masks[:, 1:].ne(0).sum().item()):,} train / "
        f"{int(val_masks[:, 1:].ne(0).sum().item()):,} validation | warmup: {warmup_steps} steps"
    )

    def get_batch(source, masks):
        indices = torch.randint(0, source.size(0), (args.batch_size,))
        batch = source[indices].to(device)
        target_mask = masks[indices, 1:].to(device)
        targets = batch[:, 1:].clone()
        targets.masked_fill_(target_mask.eq(0), 0)
        return batch[:, :-1], targets

    @torch.no_grad()
    def evaluate(source, masks):
        model.eval()
        losses = []
        for start in range(0, source.size(0), args.batch_size):
            batch = source[start:start + args.batch_size].to(device)
            target_mask = masks[start:start + args.batch_size, 1:].to(device)
            targets = batch[:, 1:].clone()
            targets.masked_fill_(target_mask.eq(0), 0)
            valid_targets = int(targets.ne(0).sum().item())
            if not valid_targets:
                continue
            _, loss = model(batch[:, :-1], targets)
            losses.append((loss.item(), valid_targets))
        model.train()
        if not losses:
            raise SystemExit("No assistant response targets were available for evaluation.")
        return sum(loss * count for loss, count in losses) / sum(count for _, count in losses)

    start_step = int(resume_checkpoint.get("step", 0)) if resume_checkpoint is not None else 0
    base_learning_rate = args.learning_rate
    if resume_checkpoint is not None:
        # Older checkpoints did not record their exact LR. Start continuation
        # conservatively at 10% of the fresh-run default rather than jumping
        # back to the beginning of the original schedule.
        saved_learning_rate = resume_checkpoint.get("learning_rate")
        base_learning_rate = min(
            args.learning_rate,
            float(saved_learning_rate) if saved_learning_rate is not None
            else args.learning_rate * 0.1,
        )
    minimum_lr = base_learning_rate * args.min_learning_rate_ratio
    same_data = (
        resume_checkpoint is not None
        and resume_checkpoint.get("corpus_sha256") == hashlib.sha256(raw).hexdigest()
        and resume_checkpoint.get("training_split_sha256") == hashlib.sha256(train_raw).hexdigest()
        and resume_checkpoint.get("validation_split_sha256") == hashlib.sha256(val_raw).hexdigest()
    )
    best_val = (
        float(resume_checkpoint.get("validation_loss", math.inf))
        if same_data else math.inf
    )
    best_step = start_step if same_data else 0
    if resume_checkpoint is not None and not same_data:
        print("Training corpus or split changed; resetting the validation baseline while preserving model weights.", flush=True)

    for step in range(start_step + 1, args.steps + 1):
        model.train()
        if resume_checkpoint is None and step <= warmup_steps:
            learning_rate = base_learning_rate * step / warmup_steps
        elif resume_checkpoint is not None:
            progress = (step - start_step) / max(1, args.steps - start_step)
            learning_rate = minimum_lr + 0.5 * (base_learning_rate - minimum_lr) * (
                1.0 + math.cos(math.pi * progress)
            )
        else:
            progress = (step - warmup_steps) / max(1, args.steps - warmup_steps)
            learning_rate = minimum_lr + 0.5 * (base_learning_rate - minimum_lr) * (
                1.0 + math.cos(math.pi * progress)
            )
        for group in optimizer.param_groups:
            group["lr"] = learning_rate

        x, y = get_batch(train_windows, train_masks)
        _, loss = model(x, y)
        optimizer.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()

        if step % args.progress_interval == 0 and step % args.eval_interval != 0 and step != args.steps:
            print(f"progress {step}/{args.steps} | train {loss.item():.4f} | lr {learning_rate:.6g}", flush=True)

        if step == 1 or step % args.eval_interval == 0 or step == args.steps:
            val_loss = evaluate(val_windows, val_masks)
            print(
                f"step {step}/{args.steps} | train {loss.item():.4f} | "
                f"validation {val_loss:.4f} | lr {learning_rate:.6g}", flush=True
            )
            if val_loss < best_val:
                best_val = val_loss
                best_step = step
                output = Path(args.output)
                output.parent.mkdir(parents=True, exist_ok=True)
                cpu_state = {
                    key: value.detach().cpu()
                    for key, value in model.state_dict().items()
                }
                tokenizer.save(args.tokenizer_output)
                tokenizer_sha256 = hashlib.sha256(Path(args.tokenizer_output).read_bytes()).hexdigest()
                manifest_path = Path(args.manifest)
                manifest_sha256 = (
                    hashlib.sha256(manifest_path.read_bytes()).hexdigest()
                    if manifest_path.is_file() else None
                )
                torch.save(
                    {
                        "format_version": 5,
                        "resumed_from_step": start_step,
                        "last_training_step": step,
                        "architecture_version": RUSModel.ARCHITECTURE_VERSION,
                        "model": cpu_state,
                        # Store optimizer and RNG state alongside the best weights.
                        # Older checkpoints remain resumable without these fields.
                        "optimizer_state": optimizer.state_dict(),
                        "torch_rng_state": torch.get_rng_state(),
                        "cuda_rng_state": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else [],
                        "python_rng_state": random.getstate(),
                        "optimizer_state_restored_on_resume": optimizer_restored,
                        "config": config,
                        "parameter_count": sum(parameter.numel() for parameter in model.parameters()),
                        "training_sequence_length": training_sequence_length,
                        "tokenizer_training_bytes": tokenizer_training_bytes,
                        "architecture": "RUS Base RMSNorm + SwiGLU decoder-only Transformer",
                        "step": step,
                        "validation_loss": best_val,
                        "learning_rate": learning_rate,
                        "seed": args.seed,
                        "training_windows": len(train_windows),
                        "validation_windows": len(val_windows),
                        "training_target_tokens": int(train_masks[:, 1:].ne(0).sum().item()),
                        "validation_target_tokens": int(val_masks[:, 1:].ne(0).sum().item()),
                        "training_objective": "assistant-response-only for role-labeled dialogue; full-text for unlabeled examples",
                        "training_documents": len(train_documents),
                        "validation_documents": len(val_documents),
                        "corpus_sha256": hashlib.sha256(raw).hexdigest(),
                        "training_split_sha256": hashlib.sha256(train_raw).hexdigest(),
                        "validation_split_sha256": hashlib.sha256(val_raw).hexdigest(),
                        "tokenizer_sha256": tokenizer_sha256,
                        "source_manifest_sha256": manifest_sha256,
                        "training_bytes": len(train_raw),
                        "validation_bytes": len(val_raw),
                        "training_tokens": sum(len(tokenizer.encode(document)) for document in train_documents),
                        "validation_tokens": sum(len(tokenizer.encode(document)) for document in val_documents),
                        "split_seed": args.seed,
                        "validation_fraction": args.validation_fraction,
                    },
                    output,
                )
                print(f"Saved best checkpoint at step {step}", flush=True)

    if resume_checkpoint is not None:
        # Record the completed continuation even when the earlier best weights
        # remain better than every checkpoint seen during this continuation.
        saved = torch.load(args.output, map_location="cpu", weights_only=True)
        saved["resumed_from_step"] = start_step
        saved["last_training_step"] = args.steps
        torch.save(saved, args.output)

    print(f"Best validation loss: {best_val:.4f} at step {best_step}", flush=True)
    print(f"Checkpoint: {args.output}")
    print(f"Tokenizer: {args.tokenizer_output}")


if __name__ == "__main__":
    main()
