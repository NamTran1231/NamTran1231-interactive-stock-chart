"""Dense OHLCV candle grouping for smooth high-density chart rendering."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, floor

from src.algorithms.range_scan import scan_range
from src.algorithms.segment_tree import SegmentTree
from src.core.candle import Candle


@dataclass(frozen=True)
class AggregatedCandle:
    """One rendered candlestick representing [start_index, end_index) of raw candles."""

    candle: Candle
    start_index: int
    end_index: int

    @property
    def count(self) -> int:
        return self.end_index - self.start_index

    @property
    def is_aggregated(self) -> bool:
        return self.count > 1

    @property
    def center_slot(self) -> float:
        return (self.start_index + self.end_index) / 2.0


def choose_group_size(
    visible_span: float,
    plot_width_px: float,
    *,
    min_candle_px: float = 4.0,
) -> int:
    """Choose the smallest integer bucket size g >= 1 so bars stay at least min_candle_px wide."""
    if visible_span <= 0 or plot_width_px <= 0 or min_candle_px <= 0:
        return 1
    max_bars = max(1.0, plot_width_px / min_candle_px)
    if visible_span <= max_bars:
        return 1
    return max(1, ceil(visible_span / max_bars))


def aggregate_visible_candles(
    candles: Sequence[Candle],
    first_visible: int,
    end_visible: int,
    group_size: int,
    *,
    segment_tree: SegmentTree | None = None,
) -> list[AggregatedCandle]:
    """Group visible candles into globally aligned index buckets [j*g, (j+1)*g).

    Each bucket preserves OHLCV semantics:
    - timestamp: first candle's timestamp.
    - open: first candle's open.
    - high: max high across bucket.
    - low: min low across bucket.
    - close: last candle's close.
    - volume: sum of volumes across bucket.

    When ``segment_tree`` is supplied and ``group_size > 1``, each bucket queries
    min_low, max_high, and volume_sum in O(log N) instead of scanning all raw candles,
    giving O(G log N) total time for G visible bars regardless of dataset size.
    """
    n = len(candles)
    if group_size < 1:
        raise ValueError("group_size must be a positive integer")
    if n == 0 or first_visible >= end_visible:
        return []

    first = max(0, first_visible)
    end = min(n, end_visible)
    if first >= end:
        return []

    if group_size == 1:
        return [
            AggregatedCandle(candle=candles[i], start_index=i, end_index=i + 1)
            for i in range(first, end)
        ]

    first_group = floor(first / group_size)
    last_group = floor((end - 1) / group_size)
    result: list[AggregatedCandle] = []

    for group_idx in range(first_group, last_group + 1):
        start = group_idx * group_size
        stop = min((group_idx + 1) * group_size, n)
        if start >= stop:
            continue
        if stop - start == 1:
            result.append(AggregatedCandle(candle=candles[start], start_index=start, end_index=stop))
            continue

        first_candle = candles[start]
        last_candle = candles[stop - 1]
        if segment_tree is not None:
            stats = segment_tree.query(start, stop)
        else:
            stats = scan_range(candles, start, stop)
        assert stats is not None

        merged = Candle(
            timestamp=first_candle.timestamp,
            open=first_candle.open,
            high=stats.max_high,
            low=stats.min_low,
            close=last_candle.close,
            volume=stats.volume_sum,
        )
        result.append(AggregatedCandle(candle=merged, start_index=start, end_index=stop))

    return result
