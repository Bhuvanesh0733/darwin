from pathlib import Path

import pytest

from darwin.config import load_config


def test_load_config_defaults(tmp_path):
    config_file = tmp_path / "darwin.toml"
    config_file.write_text("""
[target]
paths=['a']
test_command='test'
bench_command='bench'
oracle='o'
banned_imports=[]
[evolution]
population=1
survivors=1
concurrency=1
tournament_k=1
crossover_count=1
plateau_generations=1
time_budget_hours=1.0
[fitness]
speed_weight=1.0
complexity_weight=1.0
sonar_weight=1.0
""")
    config = load_config(config_file)
    assert config.target.paths == ['a']

def test_load_config_none():
    assert load_config()

def test_load_config_missing_file():
    with pytest.raises(FileNotFoundError):
        load_config(Path("nonexistent.toml"))

def test_load_config_invalid_format(tmp_path):
    config_file = tmp_path / "darwin.toml"
    config_file.write_text("""
[target]
paths=['a']
test_command='test'
bench_command='bench'
oracle='o'
banned_imports=[]
[evolution]
population=1
survivors=1
concurrency=1
tournament_k=1
crossover_count=1
plateau_generations=1
time_budget_hours=1.0
[fitness]
speed_weight=1.0
complexity_weight=1.0
sonar_weight=1.0
""")
    # Append invalid data to simulate parsing error
    with open(config_file, "a") as f:
        f.write("\n[fitness]\nspeed_weight='invalid'")
    
    with pytest.raises(ValueError, match="Invalid config format"):
        load_config(config_file)
