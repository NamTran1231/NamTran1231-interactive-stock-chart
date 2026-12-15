# Zero-Python Cheat Sheet (Send One Section to Each Member)

> **No Python background needed!**  
> Before reading your section, memorize just **5 Python symbols** (takes 1 minute):
> - `def name(...):` = defines a function
> - `self.x` = a variable stored inside this object
> - `arr[-1]` = the **last** item in a list
> - `a % b` = remainder (modulo, used to wrap around a circle)
> - `a // 2` = divide by 2 and drop the decimal (used to move up a binary tree)

---

## 1. Send to HƯNG — CSV Loader & Ring Buffer
**Your files:** `src/core/csv_loader.py` and `src/core/ring_buffer.py`

### The Concept in 30 Seconds
1. **CSV Loader (`O(N)`):** Reads the stock file row by row, checks there are 6 valid numbers (`timestamp, open, high, low, close, volume`), makes sure `low <= open/close <= high`, and rejects duplicate or out-of-order timestamps with the exact row number.
2. **Ring Buffer (`O(1)` push):** Imagine a clock with `capacity` seats (e.g. 20). New candles sit at pointer `_next` and move clockwise. When full, the pointer wraps back to seat `0` using `% capacity` and overwrites the oldest candle in **1 step (`O(1)`)** — instead of shifting the whole list (`O(K)`).

### The Only 6 Lines of Code You Need to Know (`src/core/ring_buffer.py`)
```python
self._slots[self._next] = candle               # 1. Put new candle in current seat
self._next = (self._next + 1) % self._capacity # 2. Move pointer forward; wrap to 0 at end
self._size = min(self._size + 1, self._capacity) # 3. Count filled seats (stop at capacity)

oldest = (self._next - self._size) % self._capacity # 4. Find where the oldest candle sits
for offset in range(self._size):                    # 5. Walk oldest -> newest
    candle = self._slots[(oldest + offset) % self._capacity] # 6. Wrap around while reading
```

### What to Say in Your 2-Minute Presentation
1. *"I built the CSV loader (`O(N)`) and the immutable `Candle` validator so bad or out-of-order stock data is caught immediately with the exact CSV line number."*
2. *"For recent streaming memory, I implemented a custom circular-array `RingBuffer` from scratch without `deque`, using modulo `%` wraparound."*
3. *"Adding a candle (`push`) is `O(1)` time with zero array shifting, reading the ordered snapshot (`get_all`) is `O(K)`, and total memory is fixed at `O(capacity)`."*

### 2 Likely Teacher Questions
- **Q: Why not use `list.pop(0)`?**  
  **A:** `pop(0)` shifts every remaining element left (`O(K)`). A circular array overwrites one index in `O(1)`.
- **Q: If it overwrites old candles, do we lose history?**  
  **A:** No — full history is kept separately; the Ring Buffer only keeps the latest `K` recent candles.

---

## 2. Send to PHÁT — Segment Tree & Linear Scan Oracle
**Your files:** `src/algorithms/segment_tree.py` and `src/algorithms/range_scan.py`

### The Concept in 30 Seconds
- When the user zooms or pans to candles `[left, right)`, we need **min low**, **max high**, and **total volume** to scale the chart.
- **Naive way (`scan_range`):** Loop through every visible candle → **`O(N)`** (slow on 10,000 candles).
- **Segment Tree (`O(log N)`):** Stores precomputed answers in a binary tree inside a flat array of size `2 * capacity` (power of 2). Root is at index `1`, leaves start at `capacity`, children of `i` are `2*i` and `2*i+1`, and parent of `i` is `i // 2`. Empty nodes are `None` (so negative prices work).

### The Only 8 Lines of Code You Need to Know (`src/algorithms/segment_tree.py`)
```python
left += self._capacity        # 1. Jump to leaf position for left bound
right += self._capacity       # 2. Jump to leaf position for right bound (exclusive)
result = None                 # 3. Empty identity element (not 0!)
while left < right:           # 4. Climb up until bounds meet
    if left % 2:              # 5. If left is a right-child (odd), include it now
        result = _merge(result, self._nodes[left]); left += 1
    if right % 2:             # 6. If right is odd, include right-1 now
        right -= 1; result = _merge(result, self._nodes[right])
    left //= 2; right //= 2   # 7. Move both pointers up to their parents
```
*(For `update(index, candle)`: write the leaf at `capacity + index`, then loop `node //= 2` refreshing each parent up to root `1` in `O(log N)`.)*

### What to Say in Your 2-Minute Presentation
1. *"I built an iterative bottom-up `SegmentTree` from scratch to query `min_low`, `max_high`, and `volume_sum` over any visible range `[left, right)` in `O(log N)` instead of `O(N)`."*
2. *"Building the tree is `O(N)`, querying or updating one candle is `O(log N)`, and appending new candles doubles capacity when full for amortized `O(log N)`."*
3. *"I also wrote a brute-force `scan_range` oracle (`O(N)`) and verified that our Segment Tree matches it on every test range and update."*

### 2 Likely Teacher Questions
- **Q: Is `append()` always `O(log N)`?**  
  **A:** No — it is `O(log N)` normally and `O(N)` when doubling capacity, which averages out to **amortized `O(log N)`**.
- **Q: Why use `None` instead of `0` for empty nodes?**  
  **A:** If prices are negative, `max(negative, 0)` would wrongly give `0`. `None` means "no candle here."

---

## 3. Send to DŨNG — Coordinate Math & OHLCV Grouping
**Your files:** `src/core/coordinate_math.py` and `src/algorithms/ohlcv_aggregator.py`

### The Concept in 30 Seconds
1. **Coordinate Math (`O(1)`):** Converts candle index ↔ screen X pixel and price ↔ screen Y pixel. When zooming with the mouse wheel, it keeps the candle under the mouse pinned in place (**cursor-anchored zoom**).
2. **Viewport Culling (`O(V)`):** Only computes/draws candles currently inside `[left, right)` — skips off-screen candles.
3. **Dense OHLCV Grouping (`O(G log N)`):** When zoomed out on 10,000 candles, drawing 10,000 tiny bars is unreadable and slow. So we group candles into global buckets `[j*g, (j+1)*g)`: open = first open, close = last close (`O(1)`), and high/low/volume come from **Phát's `SegmentTree.query`** in `O(log N)`!

### The Only 6 Lines of Code You Need to Know
```python
# Cursor-anchored zoom (src/core/coordinate_math.py):
anchor_world = view_left + anchor_fraction * view_span          # 1. Candle under mouse
new_span = max(1.0, min(total_count, view_span * 0.8 ** steps)) # 2. Shrink/grow width
new_left = max(0.0, min(anchor_world - anchor_fraction * new_span, total_count - new_span)) # 3. Keep mouse pinned

# OHLCV bucket (src/algorithms/ohlcv_aggregator.py):
start = group_idx * group_size                 # 4. Global bucket start
stop = min((group_idx + 1) * group_size, n)    # 5. Global bucket end (clamped)
stats = segment_tree.query(start, stop)        # 6. O(log N) min_low, max_high, volume_sum!
```

### What to Say in Your 2-Minute Presentation
1. *"I implemented the `O(1)` world-to-screen coordinate math and cursor-anchored zoom so the candle under the user's mouse stays fixed while zooming."*
2. *"To keep large datasets smooth, I cull off-screen candles and group dense views into globally aligned OHLCV buckets `[j*g, (j+1)*g)`."*
3. *"Each bucket queries Phát's `SegmentTree` in `O(log N)`, giving `O(G log N)` total time for `G` visible bars while preserving exact Open, High, Low, Close, and Volume."*

### 2 Likely Teacher Questions
- **Q: Why not use LTTB for downsampling?**  
  **A:** LTTB is for single-value line charts; it drops candles and destroys High/Low wicks. OHLCV bucketing keeps exact candlestick extremes and volume.
- **Q: Why global buckets `j * g` instead of starting from `first_visible`?**  
  **A:** Global alignment keeps bucket boundaries fixed when panning so candlesticks don't flicker or change shape.

---

## 4. Send to NAM — Replay Integration & Benchmarks
**Your files:** `src/core/replay.py` and `benchmarks/benchmark_queries.py`

### The Concept in 30 Seconds
1. **System Integration (`ReplayController`):** Connects everyone's DSA modules without ever leaking future candles past `cursor` and without rebuilding the Segment Tree on every tick.
   - Newer timestamp → **append** (`SegmentTree.append` amortized `O(log N)` + `RingBuffer.push` `O(1)`).
   - Same timestamp → **replace** latest (`SegmentTree.update` `O(log N)` + `RingBuffer.push` `O(1)`).
   - Older timestamp → **reject** (`O(1)`, increment counter, zero change).
2. **Benchmarks (`benchmark_queries.py`):** Races Phát's `SegmentTree` (`O(Q log N)`) against `scan_range` (`O(Q * N)`) on the exact same 300 random ranges (`seed=42`), proving **~40x speedup at 10,000 candles** with 100% oracle match.

### The Only 7 Lines of Code You Need to Know (`src/core/replay.py`)
```python
latest_ts = self._active[-1].timestamp   # 1. Timestamp of most recent active candle
if candle.timestamp > latest_ts:         # 2. Newer -> append to list, tree, and buffer
    self._active.append(candle); self._tree.append(candle); self._ring_buffer.push(candle)
elif candle.timestamp == latest_ts:      # 3. Same -> replace latest in O(log N), no rebuild!
    self._active[-1] = candle; self._tree.update(len(self._active) - 1, candle)
else:                                    # 4. Older -> reject safely in O(1)
    self._rejected_count += 1
```

### What to Say in Your 2-Minute Presentation
1. *"I integrated Hưng's CSV loader & Ring Buffer, Phát's Segment Tree, and Dũng's viewport/grouping into one `ReplayController` that never exposes future candles."*
2. *"On each incoming candle, we branch on timestamp: newer appends in amortized `O(log N)`, same-timestamp updates in-place in `O(log N)` without rebuilding the tree, and older stale ticks are rejected in `O(1)`."*
3. *"I also built a reproducible benchmark (`seed=42`) comparing `SegmentTree` vs linear scan: at 10,000 candles, the Segment Tree is ~40x faster and matches the oracle 100%."*

### 2 Likely Teacher Questions
- **Q: Why use `isclose` for volume but `==` for `min_low`/`max_high` in benchmarks?**  
  **A:** `min`/`max` return an exact input number unchanged, while floating-point addition order can differ by ~`1e-12` in IEEE-754.
- **Q: Why is the `O(N)` tree build cost worth it?**  
  **A:** You only build the tree **once** (`~22 ms` for 10,000 candles), and then every zoom/pan query is `~40x` faster (`0.004 ms` per query).
