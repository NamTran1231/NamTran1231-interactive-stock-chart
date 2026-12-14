# Presentation Guide — Interactive Stock Chart DSA Engine

This guide gives **Hưng, Phát, Dũng, and Nam** a step-by-step live demo script and technical algorithm explanation for presenting the product.

## Quick Launch Before Presenting

From the repository root:

```bash
source .venv/bin/activate
python -m src.main --csv tests/fixtures/candles_m2_100.csv
```

Or launch directly with 10,000 synthetic candles to showcase dense grouping & fast Segment Tree queries:

```bash
python -m src.main --synthetic 10000
```

Keep the **DSA Inspector (4 Members)** dock open on the right — each member has their own live tab (`1. Hưng`, `2. Phát`, `3. Dũng`, `4. Nam`).

---

## 1. Hưng — Data Validation & Custom Circular-Array Ring Buffer

**Files to show:** `src/core/candle.py`, `src/core/csv_loader.py`, `src/core/ring_buffer.py`  
**UI Tab:** `1. Hưng` (Ring Buffer)

### Live Demo Steps
1. Open the app with `Fixture (100)` or `Synthetic (2,000)`.
2. Click **`Replay Mode`** and press **`Play`** (or **`Step +1`**).
3. Point to the **`1. Hưng`** tab on the right:
   - Show **`Retained: K / 20`** filling up from 1 to 20.
   - Once it passes 20 candles, point to **`Wraparound: FULL (overwrote X oldest)`** and watch the oldest row drop off the top of the table as new candles arrive at the bottom.

### How to Explain the Algorithm
- **Problem:** During streaming/replay, we want bounded memory (`O(capacity)`) for the most recent `K` candles without shifting an entire list (`O(K)` per `pop(0)`).
- **Data Structure (built from scratch, no `collections.deque`):**
  - Preallocated fixed-size Python list `_slots = [None] * capacity`
  - Two integers: `_next` (write pointer) and `_size` (number of valid elements, capped at `capacity`).
- **Operations & Complexity:**
  - `push(candle)`: writes to `_slots[_next]`, advances `_next = (_next + 1) % capacity`, updates `_size = min(_size + 1, capacity)` → **`O(1)` time, `O(1)` extra space**.
  - `get_all()`: computes `oldest = (_next - _size) % capacity`, then reads `_size` slots modulo `capacity` → **`O(K)` time**, returns an independent oldest→newest snapshot.
  - `clear()`: nulls out retained references and resets pointers → **`O(K)` time**, preventing memory leaks.
- **Key Design Decision:** The Ring Buffer is *only* for recent retention; full historical candles are stored separately so zooming out never loses history.
- **Edge Cases Handled:** Rejects `capacity <= 0` or `bool`/non-int (`ValueError`); handles multiple full wraparounds; CSV loader validates strict ascending timestamps, finite numbers, `low <= min(open, close)`, `high >= max(open, close)`, and reports exact CSV line numbers on invalid rows.

---

## 2. Phát — Custom Growable Segment Tree & Range Scan Oracle

**Files to show:** `src/algorithms/segment_tree.py`, `src/algorithms/range_scan.py`, `src/algorithms/range_stats.py`  
**UI Tab:** `2. Phát` (Seg Tree)

### Live Demo Steps
1. Switch to the **`2. Phát`** tab.
2. Scroll the mouse wheel to **zoom in** and drag to **pan** across the chart.
3. Point out how the Y-axis autoscales instantaneously to the visible candles, while the inspector updates:
   - **`Visible [L, R)`**
   - **`Min Low`**, **`Max High`**, **`Total Volume`**
   - **`Tree Query (µs)`** vs **`Scan Oracle: MATCH ✓`**
4. Click **`Live Update`** in the toolbar to show a same-timestamp point update (`SegmentTree.update`) immediately updating `Max High` and `Total Volume` without rebuilding the tree.

### How to Explain the Algorithm
- **Problem:** Every time the user pans, zooms, or resizes, the chart needs `(min_low, max_high, volume_sum)` for the visible half-open interval `[left, right)` to autoscale the Y-axis. A naive linear scan (`scan_range`) takes `O(N)` per frame.
- **Data Structure (iterative bottom-up Segment Tree):**
  - Array of size `2 * capacity` where `capacity` is the smallest power of 2 `>= N`.
  - Root is at index `1`; leaves live at `[capacity .. capacity + N - 1]`.
  - Each internal node `i` merges its two children `2i` and `2i + 1` via associative `_merge(left, right)`: `min(min_low)`, `max(max_high)`, `sum(volume)`.
  - Empty nodes store `None` (the identity element) — never `0`, so negative prices work cleanly!
- **Operations & Complexity:**
  - **Build (`__init__`)**: fill leaves then walk `capacity - 1` down to `1` → **`O(N)` time, `O(N)` space**.
  - **Range Query (`query(left, right)`)**: start at `left + capacity` and `right + capacity`; while `left < right`, include odd boundary nodes and halve both indices → **`O(log N)` time, `O(1)` extra space**.
  - **Point Update (`update(index, candle)`)**: update leaf and walk up `node //= 2` to root → **`O(log N)` time**.
  - **Append (`append(candle)`)**: `O(log N)` when spare capacity exists; when full (`count == capacity`), doubles capacity and rebuilds in `O(N)` → **amortized `O(log N)`** across appends (never claimed as worst-case `O(log N)` on every single append).
- **Correctness Verification:** Every range/update test cross-checks `SegmentTree` against the brute-force `scan_range` oracle (exact `min_low`/`max_high`, tolerance check for float `volume_sum`).

---

## 3. Dũng — Viewport Culling, Coordinate Math & Dense OHLCV Aggregation

**Files to show:** `src/core/coordinate_math.py`, `src/algorithms/ohlcv_aggregator.py`, `src/ui/chart_canvas.py`  
**UI Tab:** `3. Dũng` (Viewport)

### Live Demo Steps
1. Switch to the **`3. Dũng`** tab.
2. Select **`Synthetic (10,000)`** from the **`Dataset`** dropdown.
3. Point to the chart header (`OHLCV Grouping: 34x`) and the inspector:
   - **`Group Size (g)`**: shows automatic bucketing (e.g., `34x (Aggregated)`).
   - **`Rendered Bars`**: ~300 bars drawn instead of 10,000 raw candles (**>97% fewer draw calls**!).
4. Hover over a bar to show the tooltip clearly labeling **`Aggregated (34 candles: #...–#...)`**.
5. Place the mouse over a specific candle and **scroll to zoom in**:
   - The candle under the cursor stays pinned in place (cursor-anchored zoom).
   - Once zoomed in (`<= 150` visible candles), **`Group Size (g)`** automatically drops to **`1x (Raw 1:1)`** and tooltips show individual raw candles.

### How to Explain the Algorithm
- **Coordinate Transform (`coordinate_math.py`):**
  - World coordinates are candle slots `[0, N)`.
  - `world_to_screen_x`: `plot_left + (slot - view_left) * (plot_width / view_span)` (and exact inverse `screen_to_world_x`).
  - **Cursor-anchored zoom:** record `anchor_world = view_left + fraction * view_span`, scale `new_span = clamp(view_span * 0.8^steps, 1, N)`, then solve `new_left = anchor_world - fraction * new_span` so the candle under the mouse never drifts.
- **Viewport Culling:**
  - Compute visible index bounds `[floor(view_left), ceil(view_left + view_span))` and clip with `QPainter.setClipRect(plot)`. Off-screen candles are never drawn (`O(V)` instead of `O(N)`).
- **Dense OHLCV Aggregation (`ohlcv_aggregator.py`):**
  - When zoomed out on thousands of candles, drawing 10,000 overlapping 0.1px rectangles is slow and visually unreadable.
  - Instead of LTTB (which only works on single-value line charts and destroys OHLC wicks), we use **globally aligned index buckets** `[j*g, (j+1)*g)`:
    - `open = first.open`, `close = last.close`, `timestamp = first.timestamp` (`O(1)`)
    - `high = max_high`, `low = min_low`, `volume = volume_sum` queried directly from **Phát's Segment Tree in `O(log N)` per bucket**!
  - Total aggregation time for `G` visible bars on `N` total candles is **`O(G log N)`**, independent of how many raw candles fall inside each bucket!

---

## 4. Nam (Lead) — Incremental Replay Engine & Reproducible Benchmarks

**Files to show:** `src/core/replay.py`, `src/ui/main_window.py`, `benchmarks/benchmark_queries.py`  
**UI Tab:** `4. Nam` (Replay/Bench)

### Live Demo Steps
1. Switch to the **`4. Nam`** tab.
2. Select **`Fixture (100)`**, toggle **`Replay Mode`**, and click **`Play`** / **`Pause`** / **`Step +1`** / **`Restart`** / change **`Speed`**.
3. Click **`Live Update`** → point to **`Replaces (O(log N))`** incrementing by 1 (same timestamp updates the latest bar in-place without rebuilding the tree).
4. Click **`Stale Tick`** → point to **`Rejected (stale)`** incrementing by 1 (older timestamp is rejected cleanly without mutating history, tree, or buffer).
5. Click **`Run Benchmark (500 / 2k / 10k)`** inside the tab → show the live table comparing `SegmentTree` vs `scan_range` (~4x speedup at 500, ~11x at 2,000, **~40x speedup at 10,000**, all verified against the oracle).

### How to Explain the Algorithm & Architecture
- **Incremental Stream Ingestion (`ReplayController.ingest`):**
  - Enforces strict timestamp ordering with 3 deterministic branches:
    1. `ts > latest_ts` → **append** to active history + `SegmentTree.append` (amortized `O(log N)`) + `RingBuffer.push` (`O(1)`).
    2. `ts == latest_ts` → **replace** latest candle + `SegmentTree.update` (`O(log N)`) + `RingBuffer.push` (`O(1)`).
    3. `ts < latest_ts` → **reject** and increment `rejected_count` (`O(1)`, zero mutation).
  - **No future leakage:** `source_history` is kept separate from `active_candles`, `SegmentTree`, and `RingBuffer`; charts and stats can only ever read indices `< cursor`.
  - **Restart:** resets cursor, clears `RingBuffer`, and resets active `SegmentTree` while preserving `source_history`.
- **Reproducible Benchmarking (`benchmarks/benchmark_queries.py`):**
  - Uses deterministic `seed=42`, `time.perf_counter()` for wall-clock timing, and `tracemalloc` for peak memory.
  - Verifies 100% agreement between `SegmentTree.query` and `scan_range` on every random interval before reporting speedup.

---

## Common Lecturer Q&A Cheat Sheet

| Question | Concise Answer |
| --- | --- |
| *Why not use `collections.deque(maxlen=K)` for the Ring Buffer?* | To implement the circular-array index arithmetic (`(_next + 1) % capacity`) from scratch for DSA grading, while keeping `O(1)` push and `O(K)` ordered snapshot. |
| *Is `SegmentTree.append()` always `O(log N)`?* | No — it is `O(log N)` when spare power-of-2 capacity exists and `O(N)` when doubling capacity, giving **amortized `O(log N)`** across a sequence of appends. |
| *Why not use LTTB for candlestick downsampling?* | LTTB picks representative scalar points for a line chart; candlesticks require exact `(open, high, low, close, volume)` preservation, which our globally aligned OHLCV bucket aggregator guarantees. |
| *How do you know your Segment Tree has no off-by-one bugs?* | Every unit test and the live UI oracle cross-check `SegmentTree.query(L, R)` against brute-force `scan_range(candles, L, R)` across random intervals, point updates, negative prices, and fractional volumes. |
