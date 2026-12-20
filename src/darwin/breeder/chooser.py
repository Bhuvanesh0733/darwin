import hashlib
from typing import Protocol, TypeVar

T = TypeVar("T")

class Chooser(Protocol):
    def choice(self, items: list[T]) -> T: ...
    def sample(self, items: list[T], k: int) -> list[T]: ...

class SeededChooser:
    def __init__(self, seed: int = 1337):
        self.seed = seed
        self._state = seed
        self._counter = 0

    def _next_int(self, bound: int) -> int:
        self._counter += 1
        data = f"{self.seed}:{self._counter}".encode()
        hash_val = int(hashlib.sha256(data).hexdigest(), 16)
        return hash_val % bound

    def choice(self, items: list[T]) -> T:
        if not items:
            raise ValueError("Cannot choose from empty list")
        return items[self._next_int(len(items))]

    def sample(self, items: list[T], k: int) -> list[T]:
        if k < 0:
            raise ValueError("k must be >= 0")
        k = min(k, len(items))
        
        indices = list(range(len(items)))
        result = []
        for _ in range(k):
            idx = self._next_int(len(indices))
            result.append(items[indices.pop(idx)])
        return result
