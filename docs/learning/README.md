# 4-Member DSA Learning & Study Pack

This folder contains focused, **algorithm-first study guides** for **Hưng, Phát, Dũng, and Nam**.  
You do **not** need to memorize PyQt6 UI code to succeed in the DSA defense — every guide focuses on **how CSV data enters the system, how your data structure/algorithm works step-by-step, how to hand-trace it, and how to answer lecturer questions**.

> **New to Python?** Start with the 1-page-per-member **[Zero-Python Cheat Sheet](ZERO_PYTHON_CHEATSHEET.md)** — it explains each member's concept in 30 seconds, translates the only ~6 lines of code they need to recognize, and gives exact speaking notes + teacher Q&A!

---

## Study Map by Member

| Member | Core DSA / Algorithm | Study Guide | Code Files to Read | Est. Time |
| --- | --- | --- | --- | --- |
| **1. Hưng** | CSV Validation + Circular-Array Ring Buffer | [01_hung_csv_and_ring_buffer.md](01_hung_csv_and_ring_buffer.md) | `src/core/candle.py`, `src/core/csv_loader.py`, `src/core/ring_buffer.py` | ~2 hrs |
| **2. Phát** | Bottom-Up Growable Segment Tree + Linear Scan Oracle | [02_phat_segment_tree_and_oracle.md](02_phat_segment_tree_and_oracle.md) | `src/algorithms/segment_tree.py`, `src/algorithms/range_scan.py`, `src/algorithms/range_stats.py` | ~2.5 hrs |
| **3. Dũng** | Affine Coordinate Math, Viewport Culling & OHLCV Bucket Aggregation | [03_dung_coordinates_and_ohlcv_grouping.md](03_dung_coordinates_and_ohlcv_grouping.md) | `src/core/coordinate_math.py`, `src/algorithms/ohlcv_aggregator.py` | ~2 hrs |
| **4. Nam** | Incremental Replay State Machine & Empirical Benchmarking | [04_nam_replay_and_benchmarks.md](04_nam_replay_and_benchmarks.md) | `src/core/replay.py`, `src/core/synthetic_data.py`, `benchmarks/benchmark_queries.py` | ~2 hrs |

---

## Everyone Must Know: How CSV → `list[Candle]` Works

Even though **Hưng** owns the CSV loader, **every member** should be able to explain in 30 seconds how data enters the program from a CSV file ([src/core/csv_loader.py](../../src/core/csv_loader.py) + [src/core/candle.py](../../src/core/candle.py)):

1. **Input format:** UTF-8 CSV with exact header `timestamp,open,high,low,close,volume`.
2. **Single linear pass (`O(N)` time, `O(N)` space):**
   - `csv.DictReader(file, strict=True)` reads row by row.
   - Empty file → returns `[]`. Wrong header → raises `ValueError("CSV row 1: ...")`.
   - Checks every row has all 6 columns (`None` values or extra columns → `ValueError` with `reader.line_num`).
   - Parses `timestamp` as `int` (Unix seconds) and `open, high, low, close, volume` as `float`.
3. **Immutable `Candle` validation (`Candle.__post_init__`):**
   - Rejects `bool`, `NaN`, `inf` (`math.isfinite`).
   - Rejects `volume < 0`.
   - Enforces OHLC invariant: `low <= min(open, close) <= max(open, close) <= high`.
4. **Strict monotonic timestamp check:**
   - Verifies `timestamp > candles[-1].timestamp` so duplicate or out-of-order timestamps are rejected with their exact CSV line number.

---

## Recommended Study Schedule

### Fast Track (2 Days Before Presentation)
- **Day 1 (Individual — 2 hrs):** Read your own guide, do the **hand-trace exercise on paper**, then run your interactive drill:
  ```bash
  python3 -m scripts.study_drills --member hung   # or phat / dung / nam
  ```
- **Day 2 (Team Rehearsal — 30 min):**
  1. Each member explains their algorithm in **3 minutes** without looking at notes.
  2. Teammates ask **2 random questions** from that member's Lecturer Q&A section.
  3. Practice one end-to-end handoff: **CSV → RingBuffer (Hưng) → SegmentTree (Phát) → OHLCV Grouping (Dũng) → Replay & Benchmark (Nam)**.

### Paced Track (5 Days)
- **Day 1:** Read the shared CSV section + Phase 1 (Concepts & Complexity) of your guide.
- **Day 2:** Read your actual Python source file line by line alongside Phase 2.
- **Day 3:** Complete the hand-trace exercises on paper and verify with `scripts/study_drills.py`.
- **Day 4:** Practice the 5 Lecturer Q&A cards + live code-modification exercise.
- **Day 5:** 30-minute full team mock defense.
