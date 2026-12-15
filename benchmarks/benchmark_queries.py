"""Reproducible benchmark comparing SegmentTree queries against linear range_scan.

Run from repository root:
    python -m benchmarks.benchmark_queries
"""

from dataclasses import dataclass
from math import isclose
from random import Random
import time
import tracemalloc

from src.algorithms.range_scan import scan_range
from src.algorithms.segment_tree import SegmentTree
from src.core.synthetic_data import generate_synthetic_candles


@dataclass(frozen=True)
class BenchmarkRow:
    """Measured timings and memory for one dataset size."""

    candle_count: int
    query_count: int
    tree_build_ms: float
    tree_query_total_ms: float
    scan_query_total_ms: float
    tree_peak_kb: float
    speedup: float
    all_matched: bool

    @property
    def tree_avg_us(self) -> float:
        return (self.tree_query_total_ms * 1000.0) / max(1, self.query_count)

    @property
    def scan_avg_us(self) -> float:
        return (self.scan_query_total_ms * 1000.0) / max(1, self.query_count)


def run_benchmarks(
    candle_counts: tuple[int, ...] = (500, 2_000, 10_000),
    *,
    query_count: int = 300,
    seed: int = 42,
) -> list[BenchmarkRow]:
    """Measure build time, query time, peak build memory, and exact oracle agreement."""
    rows: list[BenchmarkRow] = []

    for count in candle_counts:
        candles = generate_synthetic_candles(count, seed=seed)
        rng = Random(seed + count)
        ranges = []
        for _ in range(query_count):
            a = rng.randint(0, count - 1)
            b = rng.randint(a + 1, count)
            ranges.append((a, b))

        tracemalloc.start()
        t0 = time.perf_counter()
        tree = SegmentTree(candles)
        tree_build_ms = (time.perf_counter() - t0) * 1000.0
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        t1 = time.perf_counter()
        tree_results = [tree.query(left, right) for left, right in ranges]
        tree_query_ms = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        scan_results = [scan_range(candles, left, right) for left, right in ranges]
        scan_query_ms = (time.perf_counter() - t2) * 1000.0

        matched = True
        for t_res, s_res in zip(tree_results, scan_results):
            if t_res is None or s_res is None:
                if t_res != s_res:
                    matched = False
                    break
            elif (
                t_res.min_low != s_res.min_low
                or t_res.max_high != s_res.max_high
                or not isclose(t_res.volume_sum, s_res.volume_sum, rel_tol=1e-9, abs_tol=1e-6)
            ):
                matched = False
                break

        speedup = scan_query_ms / tree_query_ms if tree_query_ms > 0 else float("inf")
        rows.append(
            BenchmarkRow(
                candle_count=count,
                query_count=query_count,
                tree_build_ms=tree_build_ms,
                tree_query_total_ms=tree_query_ms,
                scan_query_total_ms=scan_query_ms,
                tree_peak_kb=peak_bytes / 1024.0,
                speedup=speedup,
                all_matched=matched,
            )
        )

    return rows


def format_benchmark_table(rows: list[BenchmarkRow]) -> str:
    header = (
        f"{'N':>8} | {'Queries':>7} | {'Build (ms)':>10} | "
        f"{'Tree (ms)':>9} | {'Scan (ms)':>9} | {'Speedup':>8} | {'Oracle':>6}"
    )
    sep = "-" * len(header)
    lines = [header, sep]
    for r in rows:
        status = "MATCH" if r.all_matched else "DIFF!"
        lines.append(
            f"{r.candle_count:>8,} | {r.query_count:>7} | {r.tree_build_ms:>10.2f} | "
            f"{r.tree_query_total_ms:>9.2f} | {r.scan_query_total_ms:>9.2f} | "
            f"{r.speedup:>7.1f}x | {status:>6}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    results = run_benchmarks()
    print("SegmentTree vs Linear Range Scan Benchmark (seed=42)")
    print(format_benchmark_table(results))
