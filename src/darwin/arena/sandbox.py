import asyncio
import os
import re
import site
import sys
import time
from pathlib import Path

from darwin.arena.models import CommandResult

SAFE_ENV_KEYS = ("SYSTEMROOT", "COMSPEC", "WINDIR", "TEMP", "TMP", "PATH")

def runtime_pythonpath(worktree_root: Path, repo_root: Path) -> list[Path]:
    paths = [worktree_root, repo_root]
    user_site = site.getusersitepackages()
    if user_site and os.path.exists(user_site):
        paths.append(Path(user_site))
    return paths

def resolve_safe_path(path: Path, allowed_root: Path) -> Path:
    abs_path = path.resolve()
    abs_root = allowed_root.resolve()
    if not abs_path.is_relative_to(abs_root):
        raise ValueError(f"Path {path} is not under {allowed_root}")
    return abs_path

def validate_module_name(target_module: str) -> str:
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_.]*$", target_module):
        raise ValueError(f"Invalid module name: {target_module}")
    return target_module

def build_restricted_env(extra_env: dict[str, str] | None = None, pythonpath_entries: list[Path] | None = None) -> dict[str, str]:
    env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
    if pythonpath_entries:
        env["PYTHONPATH"] = os.pathsep.join(str(p.resolve()) for p in pythonpath_entries)
    if extra_env:
        env.update(extra_env)
    return env

async def run_sandboxed_command(
    args: list[str], 
    cwd: Path, 
    allowed_root: Path, 
    timeout_s: float = 60.0, 
    env: dict[str, str] | None = None
) -> CommandResult:
    safe_cwd = resolve_safe_path(cwd, allowed_root)
    
    if not args or (args[0] != sys.executable and not Path(args[0]).exists()):
        raise ValueError("Invalid command arguments")

    start_time = time.perf_counter()
    proc = await asyncio.create_subprocess_exec(
        *args,
        cwd=str(safe_cwd),
        env=env if env is not None else build_restricted_env(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    timed_out = False
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        timed_out = True
        stdout, stderr = b"", b""
        
    duration_ms = (time.perf_counter() - start_time) * 1000
    
    return CommandResult(
        returncode=proc.returncode if proc.returncode is not None else -1,
        stdout=stdout.decode(errors="replace"),
        stderr=stderr.decode(errors="replace"),
        timed_out=timed_out,
        duration_ms=duration_ms
    )
