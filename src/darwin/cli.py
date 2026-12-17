import argparse
import json
import sys
from pathlib import Path

from darwin.config import load_config


def main(argv: list[str] | None = None) -> int:
    """Darwin CLI entry point."""
    parser = argparse.ArgumentParser(description="Darwin CLI")
    parser.add_argument("--version", action="version", version="0.1.0")
    subparsers = parser.add_subparsers(dest="command")
    
    config_parser = subparsers.add_parser("config", help="Print config summary")
    config_parser.add_argument("--path", type=Path, default="darwin.toml")
    
    args = parser.parse_args(argv)
    
    if args.command == "config":
        try:
            config = load_config(args.path, allowed_root=Path.cwd())
            print(json.dumps(config.__dict__, default=lambda o: o.__dict__, indent=2))
        except (FileNotFoundError, ValueError, KeyError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
            
    return 0
