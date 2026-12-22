import http.client
import json
import sys
import urllib.parse
from pathlib import Path

from darwin.arena.models import QualityResult
from darwin.arena.sandbox import resolve_safe_path, run_sandboxed_command


def run_ruff_check(target_path: Path, allowed_root: Path) -> list[dict[str, object]]:
    # This needs to be synchronous for now based on the requested API,
    # but run_sandboxed_command is async.
    import asyncio

    return asyncio.run(_run_ruff_async(target_path, allowed_root))


async def _run_ruff_async(target_path, allowed_root):
    safe_path = resolve_safe_path(target_path, allowed_root)
    res = await run_sandboxed_command(
        [sys.executable, "-m", "ruff", "check", str(safe_path), "--output-format", "json"],
        allowed_root,
        allowed_root,
    )
    if res.returncode not in (0, 1):
        raise RuntimeError(f"Ruff failed: {res.stderr}")
    if not res.stdout.strip():
        return []
    try:
        return json.loads(res.stdout)
    except json.JSONDecodeError:
        return []


def run_bandit_check(target_path: Path, allowed_root: Path) -> list[dict[str, object]]:
    import asyncio

    return asyncio.run(_run_bandit_async(target_path, allowed_root))


async def _run_bandit_async(target_path, allowed_root):
    safe_path = resolve_safe_path(target_path, allowed_root)
    res = await run_sandboxed_command(
        [sys.executable, "-m", "bandit", "-f", "json", str(safe_path)], allowed_root, allowed_root
    )
    if res.returncode not in (0, 1):
        raise RuntimeError(f"Bandit failed: {res.stderr}")
    if not res.stdout.strip():
        return []
    try:
        data = json.loads(res.stdout)
        return data.get("results", [])
    except json.JSONDecodeError:
        return []


def measure_local_quality(target_path: Path, allowed_root: Path) -> QualityResult:
    ruff = run_ruff_check(target_path, allowed_root)
    bandit = run_bandit_check(target_path, allowed_root)

    return QualityResult(
        ruff_issues=len(ruff),
        bandit_issues=len(bandit),
        sonar_issues=0,  # Local check doesn't know about Sonar
        quality_gate_ok=None,
        source="local",
        raw_issues=ruff + bandit,
    )


class SonarCloudClient:
    def __init__(
        self,
        project_key: str = "Bhuvanesh0733_darwin",
        token: str | None = None,
        timeout_s: float = 30.0,
    ):
        self.project_key = project_key
        self.token = token
        self.timeout = timeout_s

    def _request(self, method: str, path: str, params: dict | None = None) -> dict:
        conn = http.client.HTTPSConnection("sonarcloud.io", timeout=self.timeout)
        try:
            headers = {}
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"

            query = urllib.parse.urlencode(params) if params else ""
            url = f"{path}?{query}" if query else path

            conn.request(method, url, headers=headers)
            resp = conn.getresponse()
            if resp.status >= 400:
                raise RuntimeError(f"SonarCloud request failed: {resp.status} {resp.reason}")
            data = resp.read()
            return json.loads(data)
        finally:
            conn.close()

    def fetch_quality_gate(self, branch: str | None = None) -> dict[str, object]:
        params = {"projectKey": self.project_key}
        if branch:
            params["branch"] = branch
        return self._request("GET", "/api/qualitygates/project_status", params)

    def fetch_open_issues(self, branch: str | None = None) -> list[dict[str, object]]:
        params = {"componentKeys": self.project_key, "resolved": "false"}
        if branch:
            params["branch"] = branch
        data = self._request("GET", "/api/issues/search", params)
        return data.get("issues", [])

    def fetch_measures(
        self,
        branch: str | None = None,
        metric_keys: tuple[str, ...] = (
            "coverage",
            "duplicated_lines_density",
            "cognitive_complexity",
            "ncloc",
        ),
    ) -> dict[str, str]:
        params = {"component": self.project_key, "metricKeys": ",".join(metric_keys)}
        if branch:
            params["branch"] = branch
        data = self._request("GET", "/api/measures/component", params)
        measures = data.get("component", {}).get("measures", [])
        return {m["metric"]: str(m["value"]) for m in measures if "metric" in m and "value" in m}
