import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from darwin.arena.models import CommandResult
from darwin.breeder.tirion_runner import (
    TirionConfig,
    build_tirion_env,
    check_vortex_status,
    find_tirion_executable,
    is_retryable_failure,
    parse_result_json,
    run_tirion_mutation_async,
)
from darwin.breeder.worktree import (
    commit_worktree_changes_async,
    ensure_worktree_async,
    find_git_executable,
    list_changed_files_async,
    read_branch_file_async,
    remove_worktree_async,
    validate_branch_name,
)


# Worktree tests
def test_find_git_executable():
    with patch("shutil.which", return_value=None), pytest.raises(RuntimeError):
        find_git_executable()
    with patch("shutil.which", return_value="/usr/bin/git"):
        assert find_git_executable() == "/usr/bin/git"

def test_validate_branch_name():
    assert validate_branch_name("evo/r1/g01-c00") == "evo/r1/g01-c00"
    with pytest.raises(ValueError):
        validate_branch_name("..")
    with pytest.raises(ValueError):
        validate_branch_name("-bad")
    with pytest.raises(ValueError):
        validate_branch_name("bad space")

def test_ensure_worktree():
    async def run_test():
        with patch("darwin.breeder.worktree.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = CommandResult(0, "", "", False, 0)
            repo = Path("repo")
            wt = Path("wt")
            # Mock exists to trigger remove then add logic
            with patch.object(Path, "exists", return_value=True), \
                 patch("darwin.breeder.worktree.remove_worktree_async", new_callable=AsyncMock):
                await ensure_worktree_async(repo, wt, "b", "main", Path("."))
                assert mock_run.called
    asyncio.run(run_test())

def test_list_changed_files():
    async def run_test():
        with patch("darwin.breeder.worktree.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
            # Porcelain output with rename
            mock_run.side_effect = [
                CommandResult(0, "M  a.py\nR  old.py -> new.py", "", False, 0),
                CommandResult(0, "a.py\nnew.py", "", False, 0)
            ]
            files = await list_changed_files_async(Path("."), "main", Path("."))
            assert files == ["a.py", "new.py"]
    asyncio.run(run_test())

def test_commit_worktree_changes():
    async def run_test():
        with patch("darwin.breeder.worktree.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = CommandResult(0, "sha123", "", False, 0)
            sha = await commit_worktree_changes_async(Path("."), Path("."), ["a.py"], "msg")
            assert sha == "sha123"
    asyncio.run(run_test())

def test_read_branch_file():
    async def run_test():
        with patch("darwin.breeder.worktree.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = CommandResult(0, "content", "", False, 0)
            content = await read_branch_file_async(Path("."), "b", "f.txt")
            assert content == "content"
        with pytest.raises(ValueError):
            await read_branch_file_async(Path("."), "b", "../sec")
    asyncio.run(run_test())

def test_remove_worktree():
    async def run_test():
        with patch("darwin.breeder.worktree.run_sandboxed_command", new_callable=AsyncMock) as mock_run, \
             patch("pathlib.Path.exists", return_value=True), \
             patch("shutil.rmtree") as mock_rm:
            await remove_worktree_async(Path("."), Path("wt"), Path("."), "b", False)
            assert mock_run.called
            assert mock_rm.called
    asyncio.run(run_test())

# Runner tests
def test_find_tirion_executable():
    with patch("shutil.which", return_value="/bin/tirion"):
        assert find_tirion_executable() == Path("/bin/tirion")
    with patch("shutil.which", return_value=None), \
         patch.object(Path, "exists", return_value=False), pytest.raises(FileNotFoundError):
        find_tirion_executable()

def test_build_tirion_env():
    with patch.dict("os.environ", {"USERPROFILE": "C:\\U", "EXTRA": "VAL"}):
        env = build_tirion_env({"EXTRA": "NEW"})
        assert env["USERPROFILE"] == "C:\\U"
        assert env["EXTRA"] == "NEW"

def test_parse_result_json(tmp_path):
    res_file = tmp_path / "res.json"
    data = {
        "session_id": "s1",
        "outcome": {"status": "success"},
        "usage": {"turn": {"input_tokens": 10, "output_tokens": 5, "estimated_usd_micros": 5000}}
    }
    res_file.write_text(json.dumps(data))
    parsed = parse_result_json(res_file, tmp_path)
    assert parsed["session_id"] == "s1"
    assert parsed["input_tokens"] == 10
    assert parsed["cost_usd"] == 0.005

def test_is_retryable_failure():
    assert is_retryable_failure(75, "")
    assert is_retryable_failure(1, "rate limit")
    assert not is_retryable_failure(1, "syntax error")

def test_run_tirion_mutation_async(tmp_path):
    # 429 Retry Test
    async def run_retry_test(path):
        from darwin.breeder.models import BreedSpec
        spec = BreedSpec("v1", 1, 0, "strat", ("p1",), "p_branch", "b_name", path)
        cfg = TirionConfig(max_retries=2)
        
        with patch("darwin.breeder.tirion_runner.run_sandboxed_command", new_callable=AsyncMock) as mock_run, \
             patch("darwin.breeder.tirion_runner.find_tirion_executable") as mock_find, \
             patch("darwin.breeder.tirion_runner._safe_parse_result") as mock_parse:
            mock_find.return_value = Path("/usr/bin/tirion")
            # 429 followed by success
            mock_run.side_effect = [
                CommandResult(429, "", "429", False, 100),
                CommandResult(0, "", "", False, 1000)
            ]
            mock_parse.return_value = {"session_id": "s1", "input_tokens": 1, "output_tokens": 1, "cost_usd": 0.005}
            
            res = await run_tirion_mutation_async(spec, "prompt", path, cfg, sleep_fn=AsyncMock())
            assert res.success
            assert mock_run.call_count == 2
    asyncio.run(run_retry_test(tmp_path))

    # Exhausted retries test
    async def run_exhausted_test(path):
        from darwin.breeder.models import BreedSpec
        spec = BreedSpec("v1", 1, 0, "strat", ("p1",), "p_branch", "b_name", path)
        cfg = TirionConfig(max_retries=1)
        
        with patch("darwin.breeder.tirion_runner.run_sandboxed_command", new_callable=AsyncMock) as mock_run, \
             patch("darwin.breeder.tirion_runner.find_tirion_executable") as mock_find:
            mock_find.return_value = Path("/usr/bin/tirion")
            mock_run.return_value = CommandResult(429, "", "429", False, 100)
            
            res = await run_tirion_mutation_async(spec, "prompt", path, cfg, sleep_fn=AsyncMock())
            assert not res.success
            assert mock_run.call_count == 2
    asyncio.run(run_exhausted_test(tmp_path))

    # Exhausted retries test
    async def run_exhausted_test(path):
        from darwin.breeder.models import BreedSpec
        spec = BreedSpec("v1", 1, 0, "strat", ("p1",), "p_branch", "b_name", path)
        cfg = TirionConfig(max_retries=1)
        
        with patch("darwin.breeder.tirion_runner.run_sandboxed_command", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = CommandResult(429, "", "429", False, 100)
            
            res = await run_tirion_mutation_async(spec, "prompt", path, cfg, sleep_fn=AsyncMock())
            assert not res.success
            assert mock_run.call_count == 2
    asyncio.run(run_exhausted_test(tmp_path))

def test_check_vortex_status():
    with patch("darwin.breeder.tirion_runner.run_sandboxed_command", new_callable=AsyncMock) as mock_run, \
         patch("darwin.breeder.tirion_runner.find_tirion_executable") as mock_find:
        mock_find.return_value = Path("/usr/bin/tirion")
        mock_run.return_value = CommandResult(0, '{"ok":true}', "", False, 0)
        assert check_vortex_status(Path(".")) == {"ok": True}

    with patch("darwin.breeder.tirion_runner.find_tirion_executable") as mock_find:
        mock_find.side_effect = FileNotFoundError
        assert check_vortex_status(Path(".")) is None
