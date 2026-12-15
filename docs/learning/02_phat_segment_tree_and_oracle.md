# Study Guide 2 — Phát: Iterative Growable Segment Tree & Oracle

**Files to read:**
- `src/algorithms/range_stats.py` (10 lines)
- `src/algorithms/range_scan.py` (29 lines)
- `src/algorithms/segment_tree.py` (115 lines)
- Tests: `tests/test_range_scan.py`, `tests/test_segment_tree.py`

---

## Phase 1: Concept & Intuition (Why Segment Tree?)

### The Problem
Whenever the user pans or zooms the chart to visible candles `[left, right)`, we must compute:
- `min_low` (bottom of Y-axis)
- `max_high` (top of Y-axis)
- `volume_sum` (total visible volume)

- **Naive baseline (`scan_range`):** Loop from `left` to `right - 1` → **`O(N)` per query**. On 10,000+ candles, repeated queries lag.
- **Iterative Segment Tree (`SegmentTree`):** Precomputes partial answers in a binary tree stored in a flat array of size `2 * capacity` (where `capacity` is a power of 2 `>= N`) → **`O(log N)` per query and point update**!

### Complexity Table (Memorize This!)

| Operation | Time Complexity | Extra Space | Notes |
| --- | --- | --- | --- |
| `__init__(candles)` (Build) | **`O(N)`** | `O(N)` | Array size `< 4N` (exact: `2 * next_pow2(N)`) |
| `query(left, right)` | **`O(log N)`** | `O(1)` | Visits at most `2 * log2(capacity)` nodes |
| `update(index, candle)` | **`O(log N)`** | `O(1)` | Updates 1 leaf + climbs `log2(capacity)` parents |
| `append(candle)` | **Amortized `O(log N)`** | `O(1)` / `O(N)` on grow | `O(log N)` normally; `O(N)` when doubling capacity |
| `scan_range(candles, L, R)` | **`O(N)`** | `O(1)` | Ground-truth oracle for correctness testing |

---

## Phase 2: Tree Layout & Code Walkthrough

### 1-Indexed Power-of-2 Array Layout (Example: `N = 5`, `capacity = 8`)
```text
Index:     1           <- root covers [0, 8)
        /     \
       2       3       <- [0, 4) and [4, 8)
      / \     / \
     4   5   6   7     <- [0,2), [2,4), [4,6), [6,8)
    /\  /\  /\  /\
   8 9 10 11 12 13 14 15  <- leaves: 8..12 hold candles 0..4; 13..15 are None
```
- **Children of node `i`:** `2 * i` (left) and `2 * i + 1` (right).
- **Parent of node `i`:** `i // 2`.
- **Leaf for candle `idx`:** `capacity + idx`.
- **Identity element:** Empty slots store `None`. In `_merge(left, right)`:
  - If `left is None`: return `right`.
  - If `right is None`: return `left`.
  - Otherwise: `RangeStats(min(low), max(high), vol_sum)`.
  - **Why `None` instead of `0`?** If prices are negative (e.g., `-5.0`), `max(-5.0, 0)` would wrongly return `0`! `None` is a true algebraic identity.

### How Iterative `query(left, right)` Works (`[left, right)` half-open)
```python
left += self._capacity
right += self._capacity
result = None
while left < right:
    if left % 2:
        result = _merge(result, self._nodes[left])
        left += 1
    if right % 2:
        right -= 1
        result = _merge(result, self._nodes[right])
    left //= 2
    right //= 2
```
- **Intuition:**
  - If `left` is an **odd** index (a right child), its parent includes elements *before* `left` — so we take `_nodes[left]` now and move `left += 1`.
  - If `right` is an **odd** index (exclusive bound), `right - 1` is a left child that belongs inside our range — so we decrement `right -= 1` and take `_nodes[right]` now.
  - Then move both pointers up one level (`//= 2`).

---

## Phase 3: Hand-Trace Exercise (Do This on Paper!)

Given 5 candles with `(low, high, vol)`:
- `#0`: `(10, 15, 100)`, `#1`: `(8, 12, 200)`, `#2`: `(11, 19, 150)`, `#3`: `(9, 14, 50)`, `#4`: `(12, 16, 300)`
- `capacity = 8` (leaves at `8..12`, `13..15` are `None`).

**Trace `query(1, 4)` (candles `#1, #2, #3`):**
1. Start: `left = 1 + 8 = 9`, `right = 4 + 8 = 12`, `result = None`.
2. **Iteration 1 (`9 < 12`):**
   - `left = 9` is odd → merge `_nodes[9]` (`#1: (8, 12, 200)`), `left` becomes `10`.
   - `right = 12` is even → skip.
   - Halve: `left = 5`, `right = 6`.
3. **Iteration 2 (`5 < 6`):**
   - `left = 5` is odd → merge `_nodes[5]` (`#2..#3: (9, 19, 200)`), `left` becomes `6`.
   - `right = 6` is even → skip.
   - Halve: `left = 3`, `right = 3`. Loop ends!
4. **Final result:** `RangeStats(min_low=8, max_high=19, volume_sum=400.0)`. Notice we only touched **2 nodes**!

**Verify your understanding interactively:**
```bash
python3 -m scripts.study_drills --member phat
```

---

## Phase 4: Lecturer Q&A Defense

1. **Q: Why is `append()` amortized `O(log N)` and NOT worst-case `O(log N)`?**
   - **A:** When `count == capacity`, `_grow()` doubles capacity and rebuilds parents in `O(N)`. Across `N` appends, total rebuild work is `1 + 2 + 4 + ... + N = 2N = O(N)`, which averages `O(1)` rebuild work per append, plus `O(log N)` per leaf update = **amortized `O(log N)`**.
2. **Q: Why does `_merge` work even though `query()` merges boundary nodes in arbitrary order?**
   - **A:** Because `min`, `max`, and `+` are **associative and commutative**! (For floating-point volume addition, order can differ by ~`1e-12`, which is why oracle tests compare `volume_sum` with `math.isclose`.)
3. **Q: Why did you choose an iterative Segment Tree over a recursive one?**
   - **A:** Zero recursion overhead, `O(1)` extra stack space during `query`/`update`, and simpler power-of-2 array doubling in `_grow()`.
4. **Q: What happens if someone calls `query(3, 3)` vs `query(4, 2)`?**
   - **A:** `query(3, 3)` is a valid empty half-open range `[3, 3)` → returns `None`. `query(4, 2)` violates `0 <= left <= right <= count` → raises `IndexError`.
5. **Q: Live modification challenge — how would you also track `candle_count` or `max_volume`?**
   - **A:** Add the field to `RangeStats`, initialize it in `_leaf_stats(candle)`, and combine it in `_merge(left, right)` (e.g., `max(left.max_volume, right.max_volume)`). No tree traversal logic needs to change!
