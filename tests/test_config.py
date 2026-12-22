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
    config = load_config(config_file, allowed_root=tmp_path)
    assert config.target.paths == ["a"]


def test_load_config_none(tmp_path):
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
    assert load_config(allowed_root=tmp_path)


def test_load_config_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(Path("nonexistent.toml"), allowed_root=tmp_path)


def test_load_config_path_traversal(tmp_path):
    # Try to access a file in a parent directory relative to tmp_path
    # Note: tmp_path is often deep in OS temp, so relative path traversal
    # needs to be carefully handled.
    with pytest.raises(ValueError, match="Unsafe config path"):
        load_config(Path("../outside.toml"), allowed_root=tmp_path)


def test_load_config_non_toml_extension(tmp_path):
    invalid_file = tmp_path / "config.txt"
    invalid_file.write_text("dummy")
    with pytest.raises(ValueError, match="Unsafe config path"):
        load_config(invalid_file, allowed_root=tmp_path)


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
unknown_field=1
""")
    with pytest.raises(ValueError, match="Invalid config format"):
        load_config(config_file, allowed_root=tmp_path)
