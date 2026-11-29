"""Deterministic hashed character n-gram baseline; not a learned embedding."""
import hashlib
import math
import unicodedata
from typing import Protocol

def normalize(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())

class SemanticEncoder(Protocol):
    def encode(self, text: str) -> tuple[float, ...]: ...

class HashEncoder:
    def __init__(self, dimension: int = 128):
        if dimension < 1:
            raise ValueError("Positive dimension required")
        self.dimension = dimension

    def encode(self, text: str) -> tuple[float, ...]:
        text = normalize(text)
        vector = [0.0] * self.dimension
        for n in (1, 2, 3):
            for i in range(len(text)-n+1):
                digest = hashlib.blake2b(text[i:i+n].encode(), digest_size=8).digest()
                vector[int.from_bytes(digest, "big") % self.dimension] += 1
        norm = math.sqrt(sum(v*v for v in vector))
        return tuple(v/norm if norm else 0.0 for v in vector)

def cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    if len(a) != len(b):
        raise ValueError("Vector dimension mismatch")
    na, nb = math.hypot(*a), math.hypot(*b)
    return max(-1.0, min(1.0, sum(x*y for x,y in zip(a,b,strict=True))/(na*nb))) if na and nb else 0.0
