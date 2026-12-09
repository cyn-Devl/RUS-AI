"""A byte-level BPE tokenizer with a dedicated padding token at ID zero."""
import heapq
import json
from collections import Counter
from pathlib import Path


class ByteBPETokenizer:
    PAD_TOKEN_ID = 0

    def __init__(self, vocab=None, merges=None):
        # ID zero is reserved exclusively for padding. Raw bytes occupy 1..256.
        self.vocab = vocab if vocab is not None else [[]] + [[i] for i in range(256)]
        self.merges = merges if merges is not None else []
        self.ranks = {tuple(pair): rank for rank, pair in enumerate(self.merges)}

    @property
    def vocab_size(self):
        return len(self.vocab)

    @classmethod
    def train(cls, raw: bytes, vocab_size: int = 512, min_frequency: int = 2):
        if vocab_size < 257:
            raise ValueError("vocab_size must be at least 257 (256 bytes plus padding)")
        sequences = [[value + 1 for value in raw]]
        vocab = [[]] + [[i] for i in range(256)]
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
        """Apply BPE merges in rank order using a heap instead of rescanning the text.

        The previous implementation rescanned every adjacent token after each
        merge. This linked-list/heap implementation keeps the same merge order
        while reducing the work substantially for long English training files.
        """
        if not raw:
            return []
        tokens = [value + 1 for value in raw]
        size = len(tokens)
        previous = [index - 1 for index in range(size)]
        following = [index + 1 for index in range(size)]
        following[-1] = -1
        alive = [True] * size
        versions = [0] * size
        candidates = []

        def add_candidate(left):
            if left < 0 or not alive[left]:
                return
            right = following[left]
            if right < 0:
                return
            rank = self.ranks.get((tokens[left], tokens[right]))
            if rank is not None:
                heapq.heappush(
                    candidates,
                    (rank, left, right, versions[left], versions[right]),
                )

        for index in range(size - 1):
            add_candidate(index)

        while candidates:
            rank, left, right, left_version, right_version = heapq.heappop(candidates)
            if (
                not alive[left] or not alive[right]
                or following[left] != right
                or versions[left] != left_version
                or versions[right] != right_version
            ):
                continue

            tokens[left] = 257 + rank
            alive[right] = False
            versions[left] += 1
            versions[right] += 1
            next_index = following[right]
            following[left] = next_index
            if next_index >= 0:
                previous[next_index] = left

            add_candidate(previous[left])
            add_candidate(left)

        result = []
        index = 0
        while index >= 0:
            if alive[index]:
                result.append(tokens[index])
            index = following[index]
        return result

    def encode(self, text: str):
        return self.encode_bytes(text.encode("utf-8"))

    def decode(self, token_ids):
        raw = bytearray()
        for token_id in token_ids:
            token_id = int(token_id)
            if token_id == self.PAD_TOKEN_ID:
                continue
            if token_id < 0 or token_id >= len(self.vocab):
                raise ValueError(f"Token ID out of range: {token_id}")
            raw.extend(self.vocab[token_id])
        return raw.decode("utf-8", errors="replace")

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(
            json.dumps(
                {"version": 2, "pad_token_id": self.PAD_TOKEN_ID,
                 "vocab": self.vocab, "merges": self.merges},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("version") != 2 or data.get("pad_token_id") != cls.PAD_TOKEN_ID:
            raise ValueError("Unsupported tokenizer version or missing dedicated padding token")
        tokenizer = cls(data["vocab"], data["merges"])
        if not tokenizer.vocab or tokenizer.vocab[0] != []:
            raise ValueError("Tokenizer vocabulary does not reserve token ID zero for padding")
        return tokenizer
