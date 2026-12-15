# Study Guide 4 — Nam: Incremental Replay Engine & Empirical Benchmarks

**Files to read:**
- `src/core/replay.py` (172 lines)
- `src/core/synthetic_data.py` (46 lines)
- `benchmarks/benchmark_queries.py` (116 lines)
- Tests: `tests/test_replay.py`, `tests/test_benchmarks.py`

---

## Phase 1: Concept & Intuition

### Two Core Problems You Solve
1. **Incremental Stream Replay (`ReplayController`):**
   - Simulates a live market feed deterministically from historical CSV data.
   - Must **never leak future candles** beyond `cursor`.
   - Must handle 3 real-world streaming cases **without rebuilding the Segment Tree from scratch**:
     1. **Newer timestamp (`ts > latest`)** → Append new bar.
     2. **Same timestamp (`ts == latest`)** → Replace latest bar in-place (intra-minute price update).
     3. **Older timestamp (`ts < latest`)** → Reject stale/out-of-order bar cleanly.
2. **Empirical Complexity Benchmarking (`benchmark_queries.py`):**
   - Big-O theory predicts `SegmentTree` (`O(Q log N)`) beats `scan_range` (`O(Q * N)`).
   - Your benchmark proves it **reproducibly** (fixed `seed=42`, `perf_counter`, `tracemalloc`, and 100% oracle correctness verification).

### Complexity Table (Memorize This!)

| Operation | Time Complexity | Space | Why? |
| --- | --- | --- | --- |
| `load_all()` (Historical mode) | **`O(N)`** | `O(N)` | Builds `SegmentTree` once in `O(N)`, fills `RingBuffer` tail in `O(K)` |
| `ingest(candle)` — Append | **Amortized `O(log N)`** | `O(1)` | `list.append` `O(1)` + `tree.append` amortized `O(log N)` + `buf.push` `O(1)` |
| `ingest(candle)` — Replace | **`O(log N)`** | `O(1)` | `list[-1] = c` `O(1)` + `tree.update` `O(log N)` + `buf.push` `O(1)` |
| `ingest(candle)` — Reject | **`O(1)`** | `O(1)` | Compares timestamp, increments `rejected_count`, zero mutation |
| `restart()` | **`O(K)`** | `O(1)` | Clears `RingBuffer` (`O(K)`), resets `cursor = 0` & empty `SegmentTree` |
| `Q` Segment Tree queries | **`O(Q log N)`** | `O(1)` | Each query traverses at most `2 log2(N)` nodes |
| `Q` Linear Scan queries | **`O(Q * N)`** | `O(1)` | Each query scans up to `N` candles |

---

## Phase 2: Code Walkthrough

### 1. Three-Branch Ingestion (`src/core/replay.py`)
```python
def ingest(self, candle: Candle) -> IngestAction:
    if not self._active:
        self._active.append(candle)
        self._tree.append(candle)
        self._ring_buffer.push(candle)
        self._append_count += 1
        return "append"

    latest_ts = self._active[-1].timestamp
    if candle.timestamp > latest_ts:
        # Branch 1: strictly newer -> append
        ...
        return "append"
    if candle.timestamp == latest_ts:
        # Branch 2: same timestamp -> in-place replace (O(log N), no rebuild!)
        last_index = len(self._active) - 1
        self._active[last_index] = candle
        self._tree.update(last_index, candle)
        self._ring_buffer.push(candle)
        self._replace_count += 1
        return "replace"
    # Branch 3: older timestamp -> reject
    self._rejected_count += 1
    return "rejected"
```
- Notice how `self._tree` is **never reconstructed** inside `ingest()`! It is mutated incrementally using Phát's `append()` and `update()`.

### 2. Reproducible Benchmark (`benchmarks/benchmark_queries.py`)
- Uses `Random(seed + count)` so both `SegmentTree` and `scan_range` run on the **exact same random intervals** `[a, b)`.
- Uses `time.perf_counter()` (high-resolution monotonic clock, immune to system clock jumps unlike `time.time()`).
- Uses `tracemalloc` to measure peak memory during `SegmentTree(candles)` build.
- Cross-checks every single query result:
  - Exact `==` for `min_low` and `max_high`
  - `math.isclose(..., rel_tol=1e-9, abs_tol=1e-6)` for `volume_sum` (floating-point addition order differs between tree and linear scan!).
- **Real measured results on this machine (`Q = 300` queries, `seed = 42`):**
  - `N = 500`: Tree `0.69 ms` vs Scan `2.85 ms` → **4.1x faster**
  - `N = 2,000`: Tree `0.90 ms` vs Scan `9.74 ms` → **10.9x faster**
  - `N = 10,000`: Tree `1.27 ms` vs Scan `50.44 ms` → **39.9x faster**

---

## Phase 3: Hand-Trace Exercise (Do This on Paper!)

Start with an empty `ReplayController([], buffer_capacity=2, start_in_replay=True)` and ingest 4 events:
1. `c1(ts=1000, low=9, high=12, vol=100)` → Action: **`"append"`** | `active = [c1]` | `tree(0,1) = (9, 12, 100)`
2. `c2(ts=1060, low=10, high=15, vol=200)` → Action: **`"append"`** | `active = [c1, c2]` | `tree(0,2) = (9, 15, 300)`
3. `c2_new(ts=1060, low=8, high=18, vol=350)` → Action: **`"replace"`** | `active = [c1, c2_new]` | `tree(0,2) = (8, 18, 450)` (no rebuild!)
4. `c_old(ts=1000, low=1, high=99, vol=50)` → Action: **`"rejected"`** | `active` unchanged | `rejected_count = 1`

**Verify your understanding interactively:**
```bash
python3 -m scripts.study_drills --member nam
```

---

## Phase 4: Lecturer Q&A Defense

1. **Q: Why do you compare `min_low`/`max_high` with `==`, but `volume_sum` with `math.isclose`?**
   - **A:** `min` and `max` return an exact input float unchanged, so order never affects precision. Floating-point addition (`(a + b) + c` vs `a + (b + c)`) is not bit-for-bit associative in IEEE-754, so tree summation and linear summation can differ by `~1e-12`.
2. **Q: Why did `tree_build_ms` take `22 ms` at `N = 10,000` while 300 queries took only `1.27 ms`?**
   - **A:** Building is `O(N)` (done **once** on load), whereas each query is `O(log N)`. As soon as you run ~130+ pan/zoom frames (just ~2 seconds of interaction at 60 FPS), the `O(N)` build cost is completely paid off and the tree dominates!
3. **Q: How do you guarantee replay never leaks future candles?**
   - **A:** `source_history` is kept private (`_source`). Charts, `SegmentTree`, and `RingBuffer` only ever receive candles pushed through `step()` / `ingest()` up to `cursor`.
4. **Q: Why use `time.perf_counter()` instead of `time.time()`?**
   - **A:** `perf_counter()` is monotonic and highest-resolution; `time.time()` can jump backward/forward due to NTP clock sync and has coarser resolution on some OSes.
5. **Q: Live modification challenge — how would you add a `step_to(target_cursor)` method?**
   - **A:** If `target_cursor < self._cursor`, call `self.restart(initial_bars=target_cursor)`; otherwise call `self.step(target_cursor - self._cursor)`.
