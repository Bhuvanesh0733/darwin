import json
import random
from pathlib import Path

from arena_fixtures.bench.corpus import generate_corpus


def run_holdout(target_module_name: str) -> dict:
    import importlib
    target = importlib.import_module(target_module_name)
    
    passed = 0
    failed = 0
    
    valid_cases = [
        '{"a": 1}', 'null', 'true', 'false', '1.23', '[1,2,3]', '[]', '{}',
        '{"a": [1, 2, 3], "b": {"c": true}}', '0', '-1', '0.0', '1e10',
        '"string"', '"\\n\\r\\t"', '{"key with space": "value"}',
        '{"a":1, "b":2}', '[null, false, true]', '[[1]]',
        'true', 'false', 'null', '1', '2', '3', '{"a": 1}', '{"b": 2}',
        '[1]', '[2]', '{"a": {"b": 1}}', '"\\u0041"', '{"a": 1.5e2}',
        '{"a": true}', '{"a": null}', '[]', '{"": ""}', '{"a": "b"}',
        '{"a": "c", "b": "d"}', '{"a": 1, "b": 2, "c": 3}', '123', '0.0001'
    ]
    invalid_cases = [
        'invalid', '{"a": 1', '[1, 2', 'truee', '1.2.3', '[1,]', '{"a":1,}',
        '{"a":1,,}', '[,,]', '1.2.3.4', '{"a":}', 'true, false', '{"a": 1]',
        '[1, 2, 3}', '{"a": 1}}'
    ]
    
    for c in valid_cases:
        try:
            res = target.loads(c)
            if res == json.loads(c):
                passed += 1
            else:
                failed += 1
        except (ValueError, TypeError, KeyError):
            failed += 1
            
    for c in invalid_cases:
        try:
            target.loads(c)
            failed += 1
        except ValueError:
            passed += 1
            
    # Check .holdout/holdout_corpus.json if present
    corpus_path = Path(".holdout/holdout_corpus.json")
    if corpus_path.exists():
        with open(corpus_path, "r", encoding="utf-8") as f:
            corpus_text = f.read()
            try:
                if target.loads(corpus_text) == json.loads(corpus_text):
                    passed += 1
                else:
                    failed += 1
            except (ValueError, TypeError, KeyError):
                    failed += 1
            
    return {'passed': passed, 'failed': failed}

if __name__ == "__main__":
    out_dir = Path(".holdout")
    out_dir.mkdir(exist_ok=True)
    
    # Seeded generation
    random.seed(9001)
    generate_corpus(2_000_000, out_dir / "holdout_corpus.json", seed=9001)
    
    # Write runner code
    (out_dir / "holdout_suite.py").write_text(Path(__file__).read_text())
