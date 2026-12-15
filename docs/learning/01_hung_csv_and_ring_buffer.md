# Study Guide 1 — Hưng: CSV Validation & Custom Ring Buffer

**Files to read:**
- `src/core/candle.py` (49 lines)
- `src/core/csv_loader.py` (56 lines)
- `src/core/ring_buffer.py` (42 lines)
- Tests: `tests/test_candle.py`, `tests/test_csv_cli.py`, `tests/test_ring_buffer.py`

---

## Phase 1: Concept & Intuition (Why Ring Buffer?)

### The Problem
During live/replay streaming, we want to keep the **most recent `K` candles** in bounded memory (`O(K)`).
- **Naive Python list approach:** `recent.append(c)` then `if len(recent) > K: recent.pop(0)`.
  - Why is that bad? `list.pop(0)` shifts every remaining element left by 1 index → **`O(K)` time per push**!
- **Ring Buffer (Circular Array / Bộ đệm vòng) approach:**
  - Preallocate a fixed list of size `capacity`: `_slots = [None] * capacity`.
  - Keep two integers: `_next` (where to write next) and `_size` (how many slots are currently filled, max `capacity`).
  - When `_next` reaches the end, wrap around to `0` using modulo: `(_next + 1) % capacity`.
  - Result: **`push()` is always `O(1)`**, with zero element shifting!

### Complexity Table (Memorize This!)

| Operation | Time Complexity | Extra Space | Why? |
| --- | --- | --- | --- |
| `__init__(capacity)` | `O(capacity)` | `O(capacity)` | Preallocates `[None] * capacity` |
| `push(candle)` | **`O(1)`** | `O(1)` | Direct array index write + modulo |
| `get_all()` | **`O(K)`** | `O(K)` | Copies `K = _size` items oldest→newest |
| `is_full()` | **`O(1)`** | `O(1)` | Checks `_size == _capacity` |
| `clear()` | **`O(K)`** | `O(1)` | Nulls out `K` references to allow GC |
| `load_candles(path)` | **`O(N)`** | `O(N)` | Single pass validating `N` CSV rows |

---

## Phase 2: Line-by-Line Code Walkthrough

### 1. `RingBuffer` (`src/core/ring_buffer.py`)
```python
def push(self, candle: Candle) -> None:
    self._slots[self._next] = candle
    self._next = (self._next + 1) % self._capacity
    self._size = min(self._size + 1, self._capacity)
```
- **Crucial formula in `get_all()`:**
  ```python
  oldest = (self._next - self._size) % self._capacity
  ```
  - Before the buffer is full (`_size < _capacity`), `_next == _size`, so `oldest == 0`.
  - Once full (`_size == _capacity`), `_next` points directly at the slot that will be overwritten next — which is the **oldest** item! And `(_next - _capacity) % _capacity == _next`.

### 2. `Candle` & `load_candles` (`src/core/candle.py`, `src/core/csv_loader.py`)
- `Candle` uses `@dataclass(frozen=True)` so candles are immutable.
- `__post_init__` checks:
  1. `type(self.timestamp) is not int` (rejects `bool` too, because `isinstance(True, int)` is `True` in Python!).
  2. Every price/volume is numeric, not `bool`, and `math.isfinite(value)`.
  3. `volume >= 0` and `low <= min(open, close) <= max(open, close) <= high`.
- `load_candles(path)` validates the exact header, checks 6 columns per row, converts types, builds `Candle`, and enforces `timestamp > candles[-1].timestamp`. Every error includes `CSV row {line}`.

---

## Phase 3: Hand-Trace Exercise (Do This on Paper!)

Suppose `buf = RingBuffer(capacity=3)` and we push values `1, 2, 3, 4, 5`:

| Step | Action | `_slots` | `_next` | `_size` | `oldest = (_next - _size) % 3` | `get_all()` |
| --- | --- | --- | --- | --- | --- | --- |
| Init | `RingBuffer(3)` | `[None, None, None]` | `0` | `0` | `0` | `[]` |
| 1 | `push(1)` | `[1, None, None]` | `1` | `1` | `0` | `[1]` |
| 2 | `push(2)` | `[1, 2, None]` | `2` | `2` | `0` | `[1, 2]` |
| 3 | `push(3)` | `[1, 2, 3]` | `0` | `3` | `0` | `[1, 2, 3]` |
| 4 | `push(4)` | `[4, 2, 3]` | `1` | `3` | `1` | `[2, 3, 4]` |
| 5 | `push(5)` | `[4, 5, 3]` | `2` | `3` | `2` | `[3, 4, 5]` |

**Verify your understanding interactively:**
```bash
python3 -m scripts.study_drills --member hung
```

---

## Phase 4: Lecturer Q&A Defense

1. **Q: Why didn't you just use `collections.deque(maxlen=capacity)`?**
   - **A:** Because this is a DSA course — wrapping `deque` hides the circular-array mechanics. Implementing `_slots`, `_next`, `_size`, and modular wraparound from scratch proves we understand `O(1)` ring buffers.
2. **Q: Why does `clear()` loop `O(K)` instead of just setting `_next = 0; _size = 0`?**
   - **A:** Setting `_slots[i] = None` releases object references immediately so Python's garbage collector can reclaim the `Candle` objects instead of leaking memory in unused slots.
3. **Q: Why do you check `type(capacity) is not int` instead of `not isinstance(capacity, int)`?**
   - **A:** In Python, `bool` is a subclass of `int` (`isinstance(True, int) == True`). Using `type(x) is not int` prevents `RingBuffer(True)` from silently creating a buffer of capacity 1.
4. **Q: If the Ring Buffer overwrites old candles, do we lose chart history?**
   - **A:** No. Full history is stored separately in `ReplayController._active`. The Ring Buffer is strictly for bounded recent-candle retention.
5. **Q: Live modification challenge — how would you add a `latest()` method in `O(1)`?**
   - **A:** If `_size == 0`, return `None`; otherwise return `self._slots[(self._next - 1) % self._capacity]`.
