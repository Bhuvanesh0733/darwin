import json
import random
from pathlib import Path


def generate_corpus(target_bytes: int, path: Path, seed: int = 1337) -> dict:
    rng = random.Random(seed)
    
    def generate_value(depth=0):
        if depth > 3:
            return rng.choice([True, False, None, rng.randint(-1000, 1000)])
        
        choice = rng.random()
        if choice < 0.2:
            return rng.randint(-10**10, 10**10)
        elif choice < 0.4:
            return rng.uniform(-1e10, 1e10)
        elif choice < 0.6:
            return "".join(chr(rng.randint(32, 126)) for _ in range(rng.randint(1, 20)))
        elif choice < 0.8:
            return [generate_value(depth + 1) for _ in range(rng.randint(1, 5))]
        else:
            return {f"k{i}": generate_value(depth + 1) for i in range(rng.randint(1, 5))}

    records = []
    current_size = 2 # []
    count = 0
    while current_size < target_bytes:
        val = generate_value()
        s = json.dumps(val)
        records.append(val)
        current_size += len(s) + 2
        count += 1
    
    path.write_text(json.dumps(records))
    return {'path': str(path), 'bytes': current_size, 'records': count}
