import asyncio
import sys

import pytest

from darwin.arena.sandbox import (
    build_restricted_env,
    resolve_safe_path,
    run_sandboxed_command,
    runtime_pythonpath,
    validate_module_name,
)


def test_runtime_pythonpath(tmp_path):
    worktree_root = tmp_path / "worktree"
    repo_root = tmp_path / "repo"
    worktree_root.mkdir()
    repo_root.mkdir()

    paths = runtime_pythonpath(worktree_root, repo_root)

    assert paths[0] == worktree_root
    assert paths[1] == repo_root
    assert len(paths) >= 2


def test_resolve_safe_path(tmp_path):
    root = (tmp_path / "root").resolve()
    assert (
        resolve_safe_path(tmp_path / "root" / "file.py", root)
        == (tmp_path / "root" / "file.py").resolve()
    )
    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path / "other" / "file.py", root)
    with pytest.raises(ValueError):
        resolve_safe_path(tmp_path / "root" / ".." / "other" / "file.py", root)


def test_validate_module_name():
    assert validate_module_name("targets.tangled_json") == "targets.tangled_json"
    with pytest.raises(ValueError):
        validate_module_name("targets/tangled_json.py")
    with pytest.raises(ValueError):
        validate_module_name("bad;cmd")
    with pytest.raises(ValueError):
        validate_module_name("1abc")


def test_build_restricted_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    monkeypatch.setenv("SONAR_TOKEN", "secret")

    env = build_restricted_env(extra_env={"PYTHONPATH": "src"})

    assert "OPENAI_API_KEY" not in env
    assert "SONAR_TOKEN" not in env
    assert env["PYTHONPATH"] == "src"


def test_run_sandboxed_command(tmp_path):
    d = tmp_path / "sandbox"
    d.mkdir()

    # Success case
    result = asyncio.run(
        run_sandboxed_command([sys.executable, "-c", "print('ok')"], cwd=d, allowed_root=tmp_path)
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"

    # Invalid command
    with pytest.raises(ValueError):
        asyncio.run(run_sandboxed_command(["nonexistent_command"], cwd=d, allowed_root=tmp_path))
