from arena_fixtures.bench.bench_runner import run_benchmark
from arena_fixtures.bench.corpus import generate_corpus
from scripts.generate_holdout import run_holdout


def test_smoke_corpus(tmp_path):
    corpus_path = tmp_path / "corpus.json"
    result = generate_corpus(1000, corpus_path)  # 1KB
    assert result["bytes"] >= 1000
    assert corpus_path.exists()


def test_smoke_holdout(tmp_path):
    result = run_holdout("json")
    assert result["failed"] == 0
    assert result["passed"] >= 50


def test_smoke_benchmark(tmp_path):
    corpus_path = tmp_path / "corpus.json"
    generate_corpus(1000, corpus_path)
    res = run_benchmark("json", corpus_path, runs=1, baseline_module_name="json")
    assert "median_ms" in res
    assert "baseline_median_ms" in res
    assert res["speedup_vs_baseline"] >= 0.0
