import argparse
import dataclasses
import json
import sys
from pathlib import Path

from darwin.arena.fitness import load_baseline
from darwin.arena.sandbox import resolve_safe_path
from darwin.breeder.tirion_runner import TirionConfig
from darwin.config import load_config
from darwin.orchestrator import reconcile_interrupted_run, run_evolution_loop, verify_chain
from darwin.report.exporter import generate_run_report


def _cmd_config(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.path, allowed_root=Path.cwd())
        print(json.dumps(config.__dict__, default=lambda o: o.__dict__, indent=2))
        return 0
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _cmd_verify_chain(args: argparse.Namespace) -> int:
    try:
        events_path = resolve_safe_path(args.events, args.root)
        valid, count, msg = verify_chain(events_path, args.root)
        print(json.dumps({"valid": valid, "count": count, "message": msg}))
        return 0 if valid else 1
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _cmd_reconcile(args: argparse.Namespace) -> int:
    try:
        run_dir = resolve_safe_path(args.run_dir, Path.cwd())
        worktrees = resolve_safe_path(args.worktrees, Path.cwd())
        repo_root = resolve_safe_path(args.repo_root, Path.cwd())
        state = reconcile_interrupted_run(run_dir, repo_root, worktrees, Path.cwd())
        print(
            json.dumps(
                {
                    "run_id": state.run_id,
                    "generation": state.generation,
                    "stage": state.stage,
                    "champion_id": state.champion_id,
                    "best_fitness": state.best_fitness,
                }
            )
        )
        return 0
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _cmd_report(args: argparse.Namespace) -> int:
    try:
        run_dir = resolve_safe_path(Path(args.runs_dir) / args.run_id, Path.cwd())
        baseline_path = resolve_safe_path(Path(args.baseline), Path.cwd())
        artifacts = generate_run_report(
            run_dir, Path.cwd(), baseline_path, load_diffs=not args.no_diffs
        )
        print(json.dumps({k: str(v) for k, v in artifacts.items()}))
        return 0
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _cmd_evolve(args: argparse.Namespace) -> int:
    try:
        run_dir = resolve_safe_path(Path("runs") / args.run_id, Path.cwd())
        worktrees = resolve_safe_path(args.worktrees, Path.cwd())
        baseline_path = resolve_safe_path(args.baseline, Path.cwd())
        corpus_path = resolve_safe_path(args.corpus, Path.cwd())

        config = load_config(Path.cwd() / "darwin.toml", Path.cwd())
        updated_config = dataclasses.replace(
            config,
            evolution=dataclasses.replace(
                config.evolution, population=args.population, concurrency=args.concurrency
            ),
        )
        baseline = load_baseline(baseline_path, Path.cwd())
        tirion_cfg = TirionConfig(
            base_model=args.model,
            max_model_requests=10,
            allow_shell=False,
            timeout_s=120,
            max_retries=1,
        )

        state = run_evolution_loop(
            run_dir=run_dir,
            repo_root=Path.cwd(),
            worktrees_root=worktrees,
            config=updated_config,
            max_generations=args.generations,
            time_budget_hours=args.budget_hours,
            baseline=baseline,
            artifacts_root=run_dir / "artifacts",
            corpus_path=corpus_path,
            base_branch=args.base_branch,
            tirion_cfg=tirion_cfg,
            allowed_runs_root=Path.cwd(),
            gen_pause_s=args.gen_pause_s,
        )
        print(
            json.dumps(
                {
                    "run_id": state.run_id,
                    "generation": state.generation,
                    "stage": state.stage,
                    "champion_id": state.champion_id,
                    "best_fitness": state.best_fitness,
                }
            )
        )
        return 0
    except (FileNotFoundError, ValueError, KeyError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    """Darwin CLI entry point."""
    parser = argparse.ArgumentParser(description="Darwin CLI")
    parser.add_argument("--version", action="version", version="0.1.0")
    subparsers = parser.add_subparsers(dest="command")

    config_parser = subparsers.add_parser("config", help="Print config summary")
    config_parser.add_argument("--path", type=Path, default="darwin.toml")

    verify_parser = subparsers.add_parser("verify-chain", help="Verify chain")
    verify_parser.add_argument("--events", type=Path, required=True)
    verify_parser.add_argument("--root", type=Path, default=Path.cwd())

    reconcile_parser = subparsers.add_parser("reconcile", help="Reconcile interrupted run")
    reconcile_parser.add_argument("--run-dir", type=Path, required=True)
    reconcile_parser.add_argument("--worktrees", type=Path, default=Path(".worktrees"))
    reconcile_parser.add_argument("--repo-root", type=Path, default=Path.cwd())

    report_parser = subparsers.add_parser("report", help="Generate report")
    report_parser.add_argument("--run-id", required=True)
    report_parser.add_argument("--runs-dir", default="runs")
    report_parser.add_argument("--baseline", default="runs/baseline.json")
    report_parser.add_argument("--no-diffs", action="store_true")

    evolve_parser = subparsers.add_parser("evolve", help="Evolve")
    evolve_parser.add_argument("--run-id", required=True)
    evolve_parser.add_argument("--generations", type=int, default=10)
    evolve_parser.add_argument("--population", type=int, default=5)
    evolve_parser.add_argument("--concurrency", type=int, default=1)
    evolve_parser.add_argument("--model", default="gemini-3.1-flash-lite")
    evolve_parser.add_argument("--budget-hours", type=float, default=1.0)
    evolve_parser.add_argument("--base-branch", default="ancestor")
    evolve_parser.add_argument("--baseline", type=Path, default=Path("runs/baseline.json"))
    evolve_parser.add_argument(
        "--corpus", type=Path, default=Path(".holdout/bench_corpus_20mb.json")
    )
    evolve_parser.add_argument("--fixtures", type=Path, default=Path("arena_fixtures"))
    evolve_parser.add_argument("--worktrees", type=Path, default=Path(".worktrees"))
    evolve_parser.add_argument("--gen-pause-s", type=float, default=0.0)

    args = parser.parse_args(argv)

    if args.command == "config":
        return _cmd_config(args)
    elif args.command == "verify-chain":
        return _cmd_verify_chain(args)
    elif args.command == "reconcile":
        return _cmd_reconcile(args)
    elif args.command == "evolve":
        return _cmd_evolve(args)
    elif args.command == "report":
        return _cmd_report(args)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
