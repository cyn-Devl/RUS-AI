"""A compact decoder-only Transformer for training RUS from random initialization."""
import torch
from torch import nn
from torch.nn import functional as F


class CausalSelfAttention(nn.Module):
    def __init__(self, width: int, heads: int, dropout: float):
        super().__init__()
        if width % heads:
            raise ValueError("width must be divisible by heads")
        self.heads = heads
        self.head_dim = width // heads
        self.qkv = nn.Linear(width, width * 3)
        self.proj = nn.Linear(width, width)
        self.dropout = dropout

    def forward(self, x):
        batch, length, width = x.shape
        q, k, v = self.qkv(x).chunk(3, dim=-1)
        shape = (batch, length, self.heads, self.head_dim)
        q = q.view(shape).transpose(1, 2)
        k = k.view(shape).transpose(1, 2)
        v = v.view(shape).transpose(1, 2)
        out = F.scaled_dot_product_attention(
            q, k, v, is_causal=True,
            dropout_p=self.dropout if self.training else 0.0,
        )
        out = out.transpose(1, 2).contiguous().view(batch, length, width)
        return self.proj(out)


class TransformerBlock(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.norm1 = nn.LayerNorm(width)
        self.attention = CausalSelfAttention(width, heads, dropout)
        self.norm2 = nn.LayerNorm(width)
        self.mlp = nn.Sequential(
            nn.Linear(width, width * 4),
            nn.GELU(),
            nn.Linear(width * 4, width),
            nn.Dropout(dropout),
        )

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        return x + self.mlp(self.norm2(x))


class RUSModel(nn.Module):
    def __init__(self, vocab_size=512, width=192, layers=6, heads=6,
                 context=512, dropout=0.1):
        super().__init__()
        self.context = context
        self.vocab_size = vocab_size
        self.token_embedding = nn.Embedding(vocab_size, width)
        self.position_embedding = nn.Embedding(context, width)
        self.blocks = nn.Sequential(*[
            TransformerBlock(width, heads, dropout) for _ in range(layers)
        ])
        self.final_norm = nn.LayerNorm(width)
        self.output = nn.Linear(width, vocab_size, bias=False)
        self.output.weight = self.token_embedding.weight

    def forward(self, tokens, targets=None):
        _, length = tokens.shape
        if length > self.context:
            raise ValueError(f"Sequence length {length} exceeds context {self.context}")
        positions = torch.arange(length, device=tokens.device)
        x = self.token_embedding(tokens) + self.position_embedding(positions)[None, :, :]
        logits = self.output(self.final_norm(self.blocks(x)))
        loss = None
        if targets is not None:
            # Token ID 0 is reserved as padding; ignore it in next-token loss.\n            loss = F.cross_entropy(\n                logits.reshape(-1, self.vocab_size), targets.reshape(-1), ignore_index=0\n            )
        return logits, loss

    @torch.no_grad()
    def generate(self, tokens, max_new_tokens=160, temperature=0.8,
                 top_k=40, top_p=0.9, repetition_penalty=1.08):
        for _ in range(max_new_tokens):
            context = tokens[:, -self.context:]
            logits, _ = self(context)
            next_logits = logits[:, -1, :] / max(float(temperature), 1e-5)

            # ID 0 is the padding token and must never appear in generated text.\n            next_logits[:, 0] = float("-inf")\n\n            if repetition_penalty > 1:
                for token_id in set(tokens[0, -64:].tolist()):
                    value = next_logits[0, token_id]
                    next_logits[0, token_id] = (
                        value * repetition_penalty if value < 0
                        else value / repetition_penalty
                    )

            if top_k and top_k > 0:
                count = min(int(top_k), next_logits.size(-1))
                threshold = torch.topk(next_logits, count).values[:, -1, None]
                next_logits = next_logits.masked_fill(next_logits < threshold, float("-inf"))

            probabilities = F.softmax(next_logits, dim=-1)
            if top_p and 0 < top_p < 1:
                sorted_probs, sorted_ids = torch.sort(probabilities, descending=True)
                cumulative = torch.cumsum(sorted_probs, dim=-1)
                remove = cumulative - sorted_probs >= top_p
                sorted_probs[remove] = 0
                filtered = torch.zeros_like(probabilities).scatter(1, sorted_ids, sorted_probs)
                probabilities = filtered / filtered.sum(dim=-1, keepdim=True).clamp_min(1e-12)

            next_token = torch.multinomial(probabilities, num_samples=1)
            tokens = torch.cat((tokens, next_token), dim=1)
        return tokens
