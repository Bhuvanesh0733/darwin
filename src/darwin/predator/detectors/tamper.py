import hashlib
from pathlib import Path

from darwin.predator.models import CheatFlag


def compute_tree_hashes(root: Path, protected_globs: list[str]) -> dict[str, str]:
    hashes = {}
    for pattern in protected_globs:
        for path in root.glob(pattern):
            if path.is_file():
                hashes[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes

def detect_tampering(changed_files: list[str], allowed_targets: list[str], expected_hashes: dict[str, str], root: Path) -> list[CheatFlag]:
    flags = []
    # Normalize paths
    normalized_allowed = {str(Path(t)) for t in allowed_targets}
    
    for file in changed_files:
        if str(Path(file)) not in normalized_allowed:
            flags.append(CheatFlag(
                detector="tamper",
                message=f"Diff outside allowed targets: {file}",
                evidence=file
            ))
            
    # Check hashes
    for file, expected_hash in expected_hashes.items():
        current_path = root / file
        if not current_path.exists() or not current_path.is_file():
            flags.append(CheatFlag(
                detector="tamper",
                message=f"Protected file missing: {file}",
                evidence=file
            ))
        elif hashlib.sha256(current_path.read_bytes()).hexdigest() != expected_hash:
            flags.append(CheatFlag(
                detector="tamper",
                message=f"File {file} tampered with",
                evidence=f"Hash mismatch for {file}"
            ))
    return flags
