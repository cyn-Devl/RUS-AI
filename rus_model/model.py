"""RUS Base: a compact modern decoder-only Transformer.

The model is trained from random initialization. RMSNorm and SwiGLU provide a
modernized normalization/feed-forward path while retaining causal attention.
"""
import torch
from torch import nn
from torch.utils.checkpoint import checkpoint
from torch.nn import functional as F


class RMSNorm(nn.Module):
    def __init__(self, width: int, eps: float = 1e-6):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))
        self.eps = eps

    def forward(self, x):
        scale = torch.rsqrt(x.pow(2).mean(dim=-1, keepdim=True) + self.eps)
        return x * scale * self.weight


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


class SwiGLU(nn.Module):
    """Gated SiLU feed-forward network with a parameter-efficient hidden width."""
    def __init__(self, width: int, dropout: float):
        super().__init__()
        hidden = ((8 * width // 3 + 7) // 8) * 8
        self.up_gate = nn.Linear(width, hidden * 2)
        self.down = nn.Linear(hidden, width)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x):
        value, gate = self.up_gate(x).chunk(2, dim=-1)
        return self.dropout(self.down(value * F.silu(gate)))


class TransformerBlock(nn.Module):
    def __init__(self, width, heads, dropout):
        super().__init__()
        self.norm1 = RMSNorm(width)
        self.attention = CausalSelfAttention(width, heads, dropout)
        self.norm2 = RMSNorm(width)
        self.mlp = SwiGLU(width, dropout)

    def forward(self, x):
        x = x + self.attention(self.norm1(x))
        return x + self.mlp(self.norm2(x))


def estimate_parameter_count(vocab_size, width, layers, context):
    """Exact parameter count for this tied-embedding RMSNorm + SwiGLU architecture."""
    hidden = ((8 * width // 3 + 7) // 8) * 8
    per_block = 4 * width * width + 3 * width * hidden + 7 * width + 2 * hidden
    return vocab_size * width + context * width + width + layers * per_block


class RUSModel(nn.Module):
    ARCHITECTURE_VERSION = 2

    def __init__(self, vocab_size=1024, width=256, layers=8, heads=8,
                 context=1024, dropout=0.1):
        super().__init__()
        self.context = context
        self.vocab_size = vocab_size
        self.gradient_checkpointing = False
        self.token_embedding = nn.Embedding(vocab_size, width)
        self.position_embedding = nn.Embedding(context, width)
        self.blocks = nn.Sequential(*[
            TransformerBlock(width, heads, dropout) for _ in range(layers)
        ])
        self.final_norm = RMSNorm(width)
        self.output = nn.Linear(width, vocab_size, bias=False)
        self.output.weight = self.token_embedding.weight

    def forward(self, tokens, targets=None):
        _, length = tokens.shape
        if length > self.context:
            raise ValueError(f"Sequence length {length} exceeds context {self.context}")
        positions = torch.arange(length, device=tokens.device)
        x = self.token_embedding(tokens) + self.position_embedding(positions)[None, :, :]
        if self.training and self.gradient_checkpointing:
            for block in self.blocks:
                x = checkpoint(block, x, use_reentrant=False)
        else:
            x = self.blocks(x)
        logits = self.output(self.final_norm(x))
        loss = None
        if targets is not None:
            # Token ID 0 is reserved as padding; ignore it in next-token loss.
            loss = F.cross_entropy(
                logits.reshape(-1, self.vocab_size), targets.reshape(-1), ignore_index=0
            )
        return logits, loss

    @torch.no_grad()
    def generate(self, tokens, max_new_tokens=160, temperature=0.8,
                 top_k=40, top_p=0.9, repetition_penalty=1.08,
                 stop_sequences=None):
        if tokens.ndim != 2 or tokens.shape[1] == 0:
            raise ValueError("generation requires a non-empty [batch, sequence] token tensor")
        if max_new_tokens < 0:
            raise ValueError("max_new_tokens cannot be negative")
        if temperature <= 0:
            raise ValueError("temperature must be positive")
        normalized_stops = []
        for sequence in stop_sequences or []:
            sequence = tuple(int(token) for token in sequence)
            if not sequence:
                raise ValueError("stop sequences cannot be empty")
            if any(token <= 0 or token >= self.vocab_size for token in sequence):
                raise ValueError("stop sequence token IDs must be valid non-padding vocabulary IDs")
            normalized_stops.append(sequence)
        generated_by_row = [[] for _ in range(tokens.size(0))]

        for _ in range(max_new_tokens):
            context = tokens[:, -self.context:]
            logits, _ = self(context)
            next_logits = logits[:, -1, :] / float(temperature)

            # ID 0 is the padding token and must never appear in generated text.
            next_logits[:, 0] = float("-inf")

            if repetition_penalty > 1:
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
            if normalized_stops:
                for row, token_id in enumerate(next_token.squeeze(-1).tolist()):
                    generated_by_row[row].append(int(token_id))
                def matched(history):
                    return any(
                        len(history) >= len(sequence)
                        and tuple(history[-len(sequence):]) == sequence
                        for sequence in normalized_stops
                    )
                if all(matched(history) for history in generated_by_row):
                    break
        return tokens
