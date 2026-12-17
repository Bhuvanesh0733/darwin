# Verified APIs (Darwin)

Summary of verified APIs and environment details from the initial recon (Dec 2026):

## Machine & Runtime
- **OS**: Windows (x86_64)
- **Python**: 3.14.3
- **Node/npm**: v24.14.0 / 11.9.0

## Tools
- **Tirion**: 0.5.0.983+a793bae22837
- **SonarQube**: Standard SonarQube Cloud support (branch/PR analysis)
- **Quality**: ruff, bandit, pytest-cov, complexipy

## Key Constraints
- **Quality Gate**: Sonar way for agentic AI.
- **Coverage**: >= 80% (SonarQube Cloud), >= 95% (Project target).
- **Security**: No secrets in repo, no `NOSONAR` blocks.
