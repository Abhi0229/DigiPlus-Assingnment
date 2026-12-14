"""Time the full replay in isolated directories and verify identical results."""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

from pipeline import run

ROOT = Path(__file__).resolve().parent


def trial(folder, workers):
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "data"
        start = perf_counter()
        raw, clean = run(folder, workers, dest / "clean.csv")
        answers = []
        for script in ("metrics.py", "incidents.py", "sleeping.py"):
            result = subprocess.check_output(
                [sys.executable, ROOT / script, "--data", folder], cwd=tmp, text=True)
            answers.append(result.strip())
        elapsed = perf_counter() - start
        hashes = []
        for name in ("clean.csv", "incidents.csv", "sleeping.csv"):
            with (dest / name).open("rb") as f:
                hashes.append(hashlib.file_digest(f, "sha256").hexdigest())
        return elapsed, (raw, clean, answers, hashes)


def benchmark(folder, repeats):
    baseline = None
    times = {1: [], 4: []}
    for i in range(repeats):
        for workers in ((1, 4) if i % 2 == 0 else (4, 1)):
            elapsed, result = trial(folder.resolve(), workers)
            if baseline is None:
                baseline = result
                print(*result[2], sep="\n")
            elif result != baseline:
                raise RuntimeError(f"Output mismatch in round {i+1}, workers={workers}")
            times[workers].append(elapsed)
            print(f"Full run {i+1}, {workers} workers: {elapsed:.4f}s", flush=True)
    for workers, samples in times.items():
        seconds = median(samples)
        print(f"{workers} workers median {seconds:.4f}s, {baseline[0]/seconds:,.0f} input rows/s")
    print("All answers and all three report hashes match.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    benchmark(args.data, args.repeats)
