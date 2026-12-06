"""A small byte-level BPE tokenizer trained only on the supplied corpus."""
import json
from collections import Counter
from pathlib import Path

class ByteBPETokenizer:
    def __init__(self, vocab=None, merges=None):
        self.vocab = vocab if vocab is not None else [[i] for i in range(256)]
        self.merges = merges if merges is not None else []
        self.ranks = {tuple(pair): rank for rank, pair in enumerate(self.merges)}

    @property
    def vocab_size(self):
        return len(self.vocab)

    @classmethod
    def train(cls, raw: bytes, vocab_size: int = 512, min_frequency: int = 2):
        if vocab_size < 256:
            raise ValueError("vocab_size must be at least 256")
        sequences = [list(raw)]
        vocab = [[i] for i in range(256)]
        merges = []
        while len(vocab) < vocab_size:
            counts = Counter()
            for seq in sequences:
                counts.update(zip(seq, seq[1:]))
            if not counts:
                break
            pair, frequency = counts.most_common(1)[0]
            if frequency < min_frequency:
                break
            new_id = len(vocab)
            vocab.append(vocab[pair[0]] + vocab[pair[1]])
            merges.append([pair[0], pair[1]])
            updated = []
            for seq in sequences:
                merged = []
                i = 0
                while i < len(seq):
                    if i + 1 < len(seq) and (seq[i], seq[i + 1]) == pair:
                        merged.append(new_id)
                        i += 2
                    else:
                        merged.append(seq[i])
                        i += 1
                updated.append(merged)
            sequences = updated
        return cls(vocab, merges)

    def encode_bytes(self, raw: bytes):
        tokens = list(raw)
        while len(tokens) > 1:
            best = None
            best_rank = len(self.merges) + 1
            for i in range(len(tokens) - 1):
                rank = self.ranks.get((tokens[i], tokens[i + 1]))
                if rank is not None and rank < best_rank:
                    best = i
                    best_rank = rank
            if best is None:
                break
            tokens[best:best + 2] = [256 + best_rank]
        return tokens

    def encode(self, text: str):
        return self.encode_bytes(text.encode("utf-8"))

    def decode(self, token_ids):
        raw = bytearray()
        for token_id in token_ids:
            token_id = int(token_id)
            if token_id < 0 or token_id >= len(self.vocab):
                raise ValueError(f"Token ID out of range: {token_id}")
            raw.extend(self.vocab[token_id])
        return raw.decode("utf-8", errors="replace")

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(
            json.dumps({"version": 1, "vocab": self.vocab, "merges": self.merges},
                       ensure_ascii=False),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("version") != 1:
            raise ValueError("Unsupported tokenizer version")
        return cls(data["vocab"], data["merges"])
