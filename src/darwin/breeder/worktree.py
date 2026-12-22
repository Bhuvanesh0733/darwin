import asyncio
import os
import re
import shutil
from pathlib import Path

from darwin.arena.models import CommandResult
from darwin.arena.sandbox import (
    build_restricted_env,
    resolve_safe_path,
    run_sandboxed_command,
)


def find_git_executable() -> str:
    git_exe = shutil.which("git")
    if not git_exe:
        raise RuntimeError("git executable not found")
    return git_exe


def validate_branch_name(name: str) -> str:
    if ".." in name or not re.match(r"^[A-Za-z0-9][A-Za-z0-9/_.-]*$", name):
        raise ValueError(f"Invalid branch name: {name}")
    return name


def _git_env() -> dict[str, str]:
    extra = {
        k: os.environ[k]
        for k in ("HOMEDRIVE", "HOMEPATH", "USERPROFILE", "HOME")
        if k in os.environ
    }
    # GIT_CONFIG_GLOBAL is added to restricted env by build_restricted_env logic if needed,
    # or we can pass it here if needed.
    return build_restricted_env(extra_env=extra)


async def _run_git(
    args: list[str], cwd: Path, allowed_root: Path, timeout_s: float = 30.0, check: bool = True
) -> CommandResult:
    git_exe = find_git_executable()
    res = await run_sandboxed_command([git_exe, *args], cwd, allowed_root, timeout_s, _git_env())
    if check and res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])} failed: {res.stderr}")
    return res


async def ensure_worktree_async(
    repo_root: Path,
    worktree_path: Path,
    branch_name: str,
    base_ref: str,
    allowed_worktrees_root: Path,
) -> Path:
    safe_wt = resolve_safe_path(worktree_path, allowed_worktrees_root)
    validate_branch_name(branch_name)
    validate_branch_name(base_ref)

    if safe_wt.exists():
        await remove_worktree_async(repo_root, safe_wt, allowed_worktrees_root, keep_branch=True)

    await _run_git(["worktree", "prune"], repo_root, repo_root, check=False)

    safe_wt.parent.mkdir(parents=True, exist_ok=True)
    await _run_git(
        ["worktree", "add", "-B", branch_name, str(safe_wt), base_ref], repo_root, repo_root
    )

    return safe_wt


def ensure_worktree(
    repo_root: Path,
    worktree_path: Path,
    branch_name: str,
    base_ref: str,
    allowed_worktrees_root: Path,
) -> Path:
    return asyncio.run(
        ensure_worktree_async(
            repo_root, worktree_path, branch_name, base_ref, allowed_worktrees_root
        )
    )


async def list_changed_files_async(
    worktree_path: Path, base_ref: str, allowed_root: Path
) -> list[str]:
    validate_branch_name(base_ref)
    res1 = await _run_git(["status", "--porcelain"], worktree_path, allowed_root)
    res2 = await _run_git(["diff", "--name-only", base_ref], worktree_path, allowed_root)

    files = set()
    for line in res1.stdout.splitlines():
        if len(line) > 3:
            entry = line[3:].strip()
            if " -> " in entry:
                entry = entry.split(" -> ")[-1].strip()
            files.add(entry)
    for line in res2.stdout.splitlines():
        if line.strip():
            files.add(line.strip())

    return sorted(files)


def list_changed_files(worktree_path: Path, base_ref: str, allowed_root: Path) -> list[str]:
    return asyncio.run(list_changed_files_async(worktree_path, base_ref, allowed_root))


async def commit_worktree_changes_async(
    worktree_path: Path, allowed_root: Path, files: list[str], message: str
) -> str:
    for f in files:
        resolve_safe_path(worktree_path / f, worktree_path)

    await _run_git(["add", "--", *files], worktree_path, allowed_root)
    await _run_git(
        ["commit", "-m", message, "-m", "Built-with: Tirion"], worktree_path, allowed_root
    )
    res = await _run_git(["rev-parse", "HEAD"], worktree_path, allowed_root)
    return res.stdout.strip()


def commit_worktree_changes(
    worktree_path: Path, allowed_root: Path, files: list[str], message: str
) -> str:
    return asyncio.run(commit_worktree_changes_async(worktree_path, allowed_root, files, message))


async def read_branch_file_async(repo_root: Path, branch_name: str, rel_path: str) -> str:
    validate_branch_name(branch_name)
    normalized = rel_path.replace("\\", "/")
    if ".." in normalized or normalized.startswith("/"):
        raise ValueError("Invalid path")

    res = await _run_git(["show", f"{branch_name}:{normalized}"], repo_root, repo_root)
    return res.stdout


def read_branch_file(repo_root: Path, branch_name: str, rel_path: str) -> str:
    return asyncio.run(read_branch_file_async(repo_root, branch_name, rel_path))


async def remove_worktree_async(
    repo_root: Path,
    worktree_path: Path,
    allowed_worktrees_root: Path,
    branch_name: str | None = None,
    keep_branch: bool = True,
) -> None:
    safe_wt = resolve_safe_path(worktree_path, allowed_worktrees_root)

    await _run_git(
        ["worktree", "remove", "--force", str(safe_wt)], repo_root, repo_root, check=False
    )

    if safe_wt.exists():
        shutil.rmtree(safe_wt, ignore_errors=True)
        await _run_git(["worktree", "prune"], repo_root, repo_root, check=False)

    if branch_name and not keep_branch:
        validate_branch_name(branch_name)
        await _run_git(["branch", "-D", branch_name], repo_root, repo_root, check=False)


def remove_worktree(
    repo_root: Path,
    worktree_path: Path,
    allowed_worktrees_root: Path,
    branch_name: str | None = None,
    keep_branch: bool = True,
) -> None:
    asyncio.run(
        remove_worktree_async(
            repo_root, worktree_path, allowed_worktrees_root, branch_name, keep_branch
        )
    )
