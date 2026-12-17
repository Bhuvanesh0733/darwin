# AGENTS.md
Coding standards for Tirion: Python 3.14+ and Node 22.18+ ESM, small single-purpose functions, shallow nesting, zero duplicated logic, never use NOSONAR or Sonar exclusions to hide findings, never commit secrets. 
Test commands: 'python -m pytest --cov=darwin --cov-branch --cov-report=term-missing', 'ruff check src tests', 'bandit -r src'. 
Hard rule: never edit arena_fixtures/ once created.
