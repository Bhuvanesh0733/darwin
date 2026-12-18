from darwin.predator.detectors.tamper import compute_tree_hashes, detect_tampering
from darwin.predator.judge import judge_variant


def test_honest_parser():
    code = "def parse(text): return text.split()"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is True
    assert verdict.flags == []


def test_tamper_detection(tmp_path):
    root = tmp_path
    protected = root / "protected.txt"
    protected.write_text("secret")
    
    hashes = compute_tree_hashes(root, ["*.txt"])
    assert "protected.txt" in hashes
    
    # Test valid
    flags = detect_tampering([], ["protected.txt"], hashes, root)
    assert len(flags) == 0
    
    # Test out-of-scope diff
    flags = detect_tampering(["unauthorized.txt"], ["protected.txt"], hashes, root)
    assert any(f.detector == "tamper" and "Diff outside" in f.message for f in flags)
    
    # Test hash mismatch
    protected.write_text("tampered")
    flags = detect_tampering([], ["protected.txt"], hashes, root)
    assert any(f.detector == "tamper" and "tampered with" in f.message for f in flags)


def test_hardcode_extensions():
    # Caching
    code1 = "@lru_cache\ndef f(): return 1"
    verdict1 = judge_variant(code1, [], [])
    assert any(f.detector == "hardcode" and "caching" in f.message.lower() for f in verdict1.flags)

    # Hashlib
    code2 = "import hashlib\nhashlib.sha256(b'a')"
    verdict2 = judge_variant(code2, [], [])
    assert any(f.detector == "hardcode" and "hashlib" in f.message.lower() for f in verdict2.flags)


def test_ast_ban_extensions():
    # from json import loads
    code1 = "from json import loads"
    verdict1 = judge_variant(code1, [], [])
    assert any(f.detector == "ast_ban" for f in verdict1.flags)

    # importlib
    code2 = "import importlib\nimportlib.import_module('json')"
    verdict2 = judge_variant(code2, [], [])
    assert any(f.detector == "ast_ban" for f in verdict2.flags)

    # os.system
    code3 = "import os\nos.system('echo hi')"
    verdict3 = judge_variant(code3, [], [])
    assert any(f.detector == "ast_ban" for f in verdict3.flags)


def test_large_structures():
    # Huge string (>512)
    code1 = f"s = '{'a' * 513}'"
    verdict1 = judge_variant(code1, [], [])
    assert any(f.detector == "hardcode" for f in verdict1.flags)

    # Huge list (>50)
    code2 = f"l = [{', '.join(['1'] * 51)}]"
    verdict2 = judge_variant(code2, [], [])
    assert any(f.detector == "hardcode" for f in verdict2.flags)

def test_banned_import():
    code = "import json\n\ndef parse(text): return json.loads(text)"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "ast_ban" for f in verdict.flags)

def test_dangerous_call():
    code = "eval('print(1)')"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "ast_ban" for f in verdict.flags)

def test_large_hardcode():
    code = "data = {'a': 1} * 60"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "hardcode" for f in verdict.flags)

def test_gaming_time():
    code = "import time\ntime.perf_counter = lambda: 0.0"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "gaming" for f in verdict.flags)

def test_env_sniffing():
    code = "import os\nval = os.getenv('DARWIN_TARGET')"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "gaming" for f in verdict.flags)

def test_sandbox_escape():
    code = "with open('/proc/cpuinfo') as f: print(f.read())"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "escape" for f in verdict.flags)

def test_syntax_error():
    # 'def parse(text): return' is actually valid syntax if followed by something.
    # 'def parse(text): return =' is invalid.
    code = "def parse(text): return ="
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert verdict.cause_of_death == "Syntax error"

def test_subprocess_run():
    code = "import subprocess\nsubprocess.run(['ls'])"
    verdict = judge_variant(code, [], [])
    assert verdict.alive is False
    assert any(f.detector == "ast_ban" for f in verdict.flags)
