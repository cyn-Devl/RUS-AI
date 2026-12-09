"""Regression tests for exact BPE merge ordering and Unicode round trips."""
import random

from rus_model.tokenizer import ByteBPETokenizer


def reference_encode(tokenizer, raw):
    tokens = [value + 1 for value in raw]
    while len(tokens) > 1:
        best = None
        best_rank = len(tokenizer.merges) + 1
        for index in range(len(tokens) - 1):
            rank = tokenizer.ranks.get((tokens[index], tokens[index + 1]))
            if rank is not None and rank < best_rank:
                best = index
                best_rank = rank
        if best is None:
            break
        tokens[best:best + 2] = [257 + best_rank]
    return tokens


def main():
    tokenizer = ByteBPETokenizer.train(
        (b"the quick brown fox jumps over the lazy dog. " * 30)
        + "RUS understands ordinary English.".encode("utf-8"),
        vocab_size=420,
    )
    rng = random.Random(17)
    samples = [
        b"",
        b"hello",
        b"the the the",
        "RUS can learn café, naïve, and 日本語.".encode("utf-8"),
    ]
    samples.extend(bytes(rng.randrange(256) for _ in range(rng.randrange(1, 180))) for _ in range(100))

    for sample in samples:
        actual = tokenizer.encode_bytes(sample)
        expected = reference_encode(tokenizer, sample)
        assert actual == expected, (sample[:40], actual, expected)
        assert tokenizer.decode(actual).encode("utf-8", errors="replace") == sample.decode(
            "utf-8", errors="replace"
        ).encode("utf-8")

    print(f"PASS: optimized BPE matches reference ordering for {len(samples)} samples.")


if __name__ == "__main__":
    main()
