import hashlib
import json
import os
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from darwin.arena.sandbox import resolve_safe_path

from .models import LedgerEvent

GENESIS_HASH = "0" * 64

def format_timestamps() -> tuple[str, str]:
    now = datetime.now(UTC)
    ist = now.astimezone(timezone(timedelta(hours=5, minutes=30)))
    return now.isoformat(), ist.isoformat()

def canonical_event_hash(seq: int, utc: str, ist: str, prev_sha256: str, event: str, payload: dict[str, object]) -> str:
    # Use compact JSON representation
    data = {
        "event": event,
        "ist": ist,
        "payload": payload,
        "prev_sha256": prev_sha256,
        "seq": seq,
        "utc": utc,
    }
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

def append_event(events_path: Path, run_dir: Path, event: str, payload: dict[str, object] | None = None) -> LedgerEvent:
    safe_path = resolve_safe_path(events_path, run_dir)
    payload = payload or {}
    
    seq = 0
    prev_sha = GENESIS_HASH
    
    if safe_path.exists():
        with open(safe_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            if lines:
                last_line = json.loads(lines[-1])
                seq = last_line["seq"] + 1
                prev_sha = last_line["sha256"]
    
    utc, ist = format_timestamps()
    sha256 = canonical_event_hash(seq, utc, ist, prev_sha, event, payload)
    
    entry = LedgerEvent(seq, utc, ist, prev_sha, event, payload, sha256)
    
    with open(safe_path, "a", encoding="utf-8") as f:
        json.dump(asdict_ledger(entry), f, separators=(",", ":"))
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
        
    return entry

def asdict_ledger(event: LedgerEvent) -> dict[str, object]:
    return {
        "seq": event.seq,
        "utc": event.utc,
        "ist": event.ist,
        "prev_sha256": event.prev_sha256,
        "event": event.event,
        "payload": event.payload,
        "sha256": event.sha256,
    }

def verify_chain(events_path: Path, run_dir: Path) -> tuple[bool, int, str]:
    safe_path = resolve_safe_path(events_path, run_dir)
    if not safe_path.exists():
        return True, 0, "empty"
    
    with open(safe_path, "r", encoding="utf-8") as f:
        lines = f.readlines()
    
    if not lines:
        return True, 0, "empty"
    
    expected_prev = GENESIS_HASH
    
    for expected_seq, line in enumerate(lines):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            return False, expected_seq, "invalid json"
            
        if entry["seq"] != expected_seq:
            return False, expected_seq, "seq mismatch"
        if entry["prev_sha256"] != expected_prev:
            return False, expected_seq, "prev hash mismatch"
        
        calculated = canonical_event_hash(
            entry["seq"], entry["utc"], entry["ist"], 
            entry["prev_sha256"], entry["event"], entry["payload"]
        )
        if entry["sha256"] != calculated:
            return False, expected_seq, "hash mismatch"
            
        expected_prev = entry["sha256"]
        
    return True, len(lines), "ok"
