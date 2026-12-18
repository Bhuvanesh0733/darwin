import json
import statistics
import subprocess
import sys
from pathlib import Path


def run_benchmark(target_module_name, corpus_path, runs=5, baseline_module_name=None):
    results = []
    baseline_results = []
    
    script_code = """
import sys, importlib, time
target_mod = importlib.import_module(sys.argv[1])
text = sys.stdin.read()
start = time.perf_counter()
target_mod.loads(text)
end = time.perf_counter()
print((end - start) * 1000)
"""
    
    text = Path(corpus_path).read_text(encoding="utf-8")

    for _ in range(runs):
        # Target
        proc = subprocess.run([sys.executable, "-c", script_code, target_module_name], input=text, capture_output=True, text=True, check=True)
        results.append(float(proc.stdout.strip()))
        
        if baseline_module_name:
            # Baseline
            proc = subprocess.run([sys.executable, "-c", script_code, baseline_module_name], input=text, capture_output=True, text=True, check=True)
            baseline_results.append(float(proc.stdout.strip()))
    
    file_size_mb = Path(corpus_path).stat().st_size / (1024 * 1024)
    median_ms = statistics.median(results)
    
    res = {
        "median_ms": median_ms,
        "min_ms": min(results),
        "max_ms": max(results),
        "throughput_mb_s": file_size_mb / (median_ms / 1000)
    }
    
    if baseline_module_name:
        b_median_ms = statistics.median(baseline_results)
        res.update({
            "baseline_median_ms": b_median_ms,
            "speedup_vs_baseline": b_median_ms / median_ms
        })
        
    return res

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True)
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--baseline")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.target, args.corpus, args.runs, args.baseline)))
