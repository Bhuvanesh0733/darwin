# Darwin

Darwin is a Python + Omega overnight code-evolution agent framework for the Night Shift hackathon. It breeds variants, kills the weak, keeps the fittest, and leaves a morning report.

## Architecture Summary
- **Omega Orchestration**: Coordinates multi-agent parallel evolution runs.
- **Tirion Headless Breeder**: Evolves and refines variant implementations.
- **Deterministic Python Arena & Predator**: Rigorously tests and benchmarks code specimens.
- **SonarQube Pressure**: Enforces strict quality gates on every iteration.

Note: The primary target `tangled_json` is a purpose-written legacy-style baseline while Darwin itself is target-agnostic via `darwin.toml`.

## Quickstart
```bash
pip install -e .
python -m pytest --cov=darwin --cov-branch --cov-report=term-missing
```

## Reproduction
```bash
darwin --version
```
