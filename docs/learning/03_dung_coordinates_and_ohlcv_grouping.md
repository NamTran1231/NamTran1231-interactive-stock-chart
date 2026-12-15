# Study Guide 3 — Dũng: Coordinate Math, Viewport Culling & OHLCV Grouping

**Files to read:**
- `src/core/coordinate_math.py` (62 lines)
- `src/algorithms/ohlcv_aggregator.py` (97 lines)
- Tests: `tests/test_aggregator_and_coords.py`

---

## Phase 1: Concept & Intuition

### Three Algorithmic Problems You Solve
1. **World ↔ Screen Coordinate Mapping (`O(1)`):**
   - Data lives in **world space** (candle index `0..N-1` and price `low..high`).
   - Screen lives in **pixel space** (`plot_left..plot_right`, `plot_top..plot_bottom`, where Y grows *downward*).
2. **Cursor-Anchored Zoom (`O(1)`):**
   - When zooming in/out with the scroll wheel, the candle directly under the mouse cursor must stay at the exact same pixel — it should not jump away!
3. **Dense OHLCV Bucket Aggregation (`O(G log N)`):**
   - If you have 10,000 candles on an 800px screen, each candle would be `0.08 px` wide (unreadable and slow to draw).
   - Instead of drawing all 10,000 candles (`O(N)`), we group adjacent candles into globally aligned buckets `[j*g, (j+1)*g)` and preserve **exact OHLCV** semantics using Phát's `SegmentTree`!

### Complexity Table (Memorize This!)

| Operation | Time Complexity | Space | Why? |
| --- | --- | --- | --- |
| `world_to_screen_x` / `screen_to_world_x` | **`O(1)`** | `O(1)` | Simple affine linear formula |
| `zoom_viewport` | **`O(1)`** | `O(1)` | Clamped scaling + anchor subtraction |
| Viewport Culling (`[floor(L), ceil(L+S))`) | **`O(V)`** | `O(1)` | Only visits `V` visible slots, skips off-screen |
| `aggregate_visible_candles` (with `SegmentTree`) | **`O(G log N)`** | `O(G)` | `G` output buckets × `O(log N)` tree query each |
| `aggregate_visible_candles` (without tree / scan) | **`O(V)`** | `O(G)` | Scans every raw candle in `[first, end)` |

---

## Phase 2: Formulas & Code Walkthrough

### 1. Affine Transform (`src/core/coordinate_math.py`)
```python
# World slot -> Screen pixel X
screen_x = plot_left + (slot - view_left) * (plot_width / view_span)

# Inverse: Screen pixel X -> World slot
world_x = view_left + (screen_x - plot_left) / plot_width * view_span
```
- Notice `screen_to_world_x(world_to_screen_x(slot)) == slot` (exact algebraic inverse!).
- **Vertical Y inversion:** Higher price must be near `plot_top`, lower price near `plot_bottom`:
  ```python
  y = plot_top + (high - price) / (high - low) * plot_height
  ```
  - **Edge cases handled:** If `high == low` (flat prices), returns `plot_top + plot_height / 2` (no division by zero!). If `high - low == inf` (extreme float prices), scales both by `max(abs(low), abs(high))` first to avoid overflow.

### 2. Cursor-Anchored Zoom Algebra
Let `f = anchor_fraction` (`0.0` at left edge, `1.0` at right edge):
1. World coordinate under cursor *before* zoom: `anchor = view_left + f * view_span`
2. Compute new span: `new_span = clamp(view_span * 0.8^steps, 1.0, N)`
3. We want `new_left + f * new_span == anchor` → solve for `new_left`:
   ```python
   new_left = clamp(anchor - f * new_span, 0.0, N - new_span)
   ```

### 3. Global OHLCV Bucketing (`src/algorithms/ohlcv_aggregator.py`)
- Bucket size: `g = ceil(visible_span / (plot_width / min_candle_px))`.
- Bucket `j` always covers `[j * g, min((j + 1) * g, N))`:
  - `timestamp = candles[start].timestamp` (`O(1)`)
  - `open = candles[start].open` (`O(1)`)
  - `close = candles[stop - 1].close` (`O(1)`)
  - `low, high, volume = segment_tree.query(start, stop)` (**`O(log N)`**!)
- **Why global index alignment `[j*g, (j+1)*g)` instead of starting at `first_visible`?**
  - If buckets started at `first_visible`, panning left/right by 1 candle would shift every bucket boundary and make candlesticks flicker/morph wildly! Global alignment keeps bucket boundaries rock-solid while panning.

---

## Phase 3: Hand-Trace Exercise (Do This on Paper!)

1. **Zoom trace:** `N = 500`, `view_left = 20.0`, `view_span = 100.0`, `anchor_fraction = 0.5`, `wheel_steps = 1` (`zoom_factor = 0.8`):
   - `anchor_world = 20 + 0.5 * 100 = 70.0`
   - `new_span = 100 * 0.8 = 80.0`
   - `new_left = 70.0 - 0.5 * 80.0 = 30.0`
   - Check: `new_left + 0.5 * new_span = 30 + 40 = 70.0` (exact match!).

2. **OHLCV grouping trace:** `N = 12` candles, `group_size = 5`, visible `[0, 12)`:
   - `first_group = floor(0 / 5) = 0`, `last_group = floor(11 / 5) = 2`
   - Group `0`: `[0, 5)` (5 candles)
   - Group `1`: `[5, 10)` (5 candles)
   - Group `2`: `[10, 12)` (clamped to `N = 12`, 2 candles!)

**Verify your understanding interactively:**
```bash
python3 -m scripts.study_drills --member dung
```

---

## Phase 4: Lecturer Q&A Defense

1. **Q: Why didn't you use LTTB (Largest-Triangle-Three-Buckets) to downsample candles?**
   - **A:** LTTB selects representative scalar `(x, y)` points for a **line chart**. If you drop candles with LTTB, you lose true `high`/`low` wicks and total `volume`! OHLCV bucket aggregation preserves exact open, max high, min low, last close, and summed volume.
2. **Q: Why is `O(G log N)` better than scanning each bucket `O(V)`?**
   - **A:** When zoomed all the way out on `N = 100,000` candles with `G = 300` bars on screen, scanning visits `100,000` candles, whereas `G` Segment Tree queries touch only `~300 * 17 ≈ 5,100` operations — independent of bucket size!
3. **Q: Why align buckets globally at `j * g` instead of `first_visible + j * g`?**
   - **A:** Global alignment guarantees a bucket's candles don't change as you pan across the chart, eliminating visual flickering.
4. **Q: What prevents division-by-zero when all visible candles have the same price (e.g., `100.0`)?**
   - **A:** `price_to_screen_y` checks `if not scaled_span:` and returns `plot_top + plot_height / 2.0`, centering the flat line safely.
5. **Q: Live modification challenge — how would you find which bucket the mouse is hovering over in `O(1)`?**
   - **A:** Compute `index = floor(screen_to_world_x(mouse_x, ...))`, then `group_idx = floor(index / group_size)`, which maps directly to `[group_idx * group_size, min((group_idx + 1) * group_size, N))` in `O(1)`!
