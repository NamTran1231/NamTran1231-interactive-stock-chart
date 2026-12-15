"""Deterministic offline replay controller integrating SegmentTree and RingBuffer."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from src.algorithms.range_stats import RangeStats
from src.algorithms.segment_tree import SegmentTree
from src.core.candle import Candle
from src.core.ring_buffer import RingBuffer

IngestAction = Literal["append", "replace", "rejected"]


@dataclass(frozen=True)
class ReplaySnapshot:
    """Read-only state summary for UI panels and tests."""

    mode: Literal["historical", "replay"]
    total_source: int
    cursor: int
    active_count: int
    append_count: int
    replace_count: int
    rejected_count: int
    buffer_capacity: int
    buffer_size: int
    buffer_full: bool
    is_finished: bool


class ReplayController:
    """Manage source history, active prefix, SegmentTree, and RingBuffer.

    Contract guarantees (see docs/interfaces.md):
    - Active prefix never exposes candles beyond ``cursor``.
    - Newer timestamp -> append to active history & SegmentTree (amortized O(log N))
      and push to RingBuffer (O(1)).
    - Same timestamp as latest -> replace latest in active history & SegmentTree
      (O(log N)), and push to RingBuffer (O(1)).
    - Older timestamp -> reject and increment ``rejected_count`` without mutating state.
    - ``restart()`` resets cursor, active history, SegmentTree, and RingBuffer while
      preserving ``source_history``.
    """

    def __init__(
        self,
        source_candles: Sequence[Candle],
        *,
        buffer_capacity: int = 20,
        start_in_replay: bool = False,
    ) -> None:
        self._source: tuple[Candle, ...] = tuple(source_candles)
        self._buffer_capacity = buffer_capacity
        self._ring_buffer = RingBuffer(buffer_capacity)
        self._active: list[Candle] = []
        self._tree = SegmentTree(())
        self._cursor = 0
        self._append_count = 0
        self._replace_count = 0
        self._rejected_count = 0
        self._mode: Literal["historical", "replay"] = "replay" if start_in_replay else "historical"

        if not start_in_replay:
            self.load_all()

    @property
    def source_history(self) -> tuple[Candle, ...]:
        return self._source

    @property
    def active_candles(self) -> list[Candle]:
        """Active prefix currently visible to charts and statistics."""
        return self._active

    @property
    def segment_tree(self) -> SegmentTree:
        return self._tree

    @property
    def ring_buffer(self) -> RingBuffer:
        return self._ring_buffer

    @property
    def cursor(self) -> int:
        return self._cursor

    @property
    def mode(self) -> Literal["historical", "replay"]:
        return self._mode

    @property
    def is_finished(self) -> bool:
        return self._cursor >= len(self._source)

    def snapshot(self) -> ReplaySnapshot:
        return ReplaySnapshot(
            mode=self._mode,
            total_source=len(self._source),
            cursor=self._cursor,
            active_count=len(self._active),
            append_count=self._append_count,
            replace_count=self._replace_count,
            rejected_count=self._rejected_count,
            buffer_capacity=self._buffer_capacity,
            buffer_size=len(self._ring_buffer.get_all()),
            buffer_full=self._ring_buffer.is_full(),
            is_finished=self.is_finished,
        )

    def set_source(
        self,
        source_candles: Sequence[Candle],
        *,
        start_in_replay: bool = False,
    ) -> None:
        """Replace the dataset and reset active indexes cleanly."""
        self._source = tuple(source_candles)
        if start_in_replay:
            self.restart()
        else:
            self.load_all()

    def load_all(self) -> None:
        """Switch to historical mode: build SegmentTree once in O(N) and populate RingBuffer."""
        self._mode = "historical"
        self._active = list(self._source)
        self._tree = SegmentTree(self._active)
        self._ring_buffer.clear()
        # Only the most recent K candles need to be pushed for the buffer snapshot,
        # but pushing the tail preserves exact recent-retention semantics in O(K).
        tail = self._active[-self._buffer_capacity:] if self._active else []
        for candle in tail:
            self._ring_buffer.push(candle)
        self._cursor = len(self._source)
        self._append_count = len(self._active)
        self._replace_count = 0
        self._rejected_count = 0

    def restart(self, *, initial_bars: int = 0) -> None:
        """Enter replay mode from cursor 0 (or an optional initial prefix)."""
        if initial_bars < 0:
            raise ValueError("initial_bars must be non-negative")
        self._mode = "replay"
        self._active = []
        self._tree = SegmentTree(())
        self._ring_buffer.clear()
        self._cursor = 0
        self._append_count = 0
        self._replace_count = 0
        self._rejected_count = 0
        if initial_bars:
            self.step(initial_bars)

    def ingest(self, candle: Candle) -> IngestAction:
        """Apply one incoming candle incrementally without rebuilding the tree."""
        if not self._active:
            self._active.append(candle)
            self._tree.append(candle)
            self._ring_buffer.push(candle)
            self._append_count += 1
            return "append"

        latest_ts = self._active[-1].timestamp
        if candle.timestamp > latest_ts:
            self._active.append(candle)
            self._tree.append(candle)
            self._ring_buffer.push(candle)
            self._append_count += 1
            return "append"

        if candle.timestamp == latest_ts:
            last_index = len(self._active) - 1
            self._active[last_index] = candle
            self._tree.update(last_index, candle)
            self._ring_buffer.push(candle)
            self._replace_count += 1
            return "replace"

        self._rejected_count += 1
        return "rejected"

    def step(self, count: int = 1) -> int:
        """Reveal up to ``count`` next candles from source_history.

        Returns the number of source candles consumed.
        """
        if count <= 0:
            return 0
        self._mode = "replay"
        consumed = 0
        while consumed < count and self._cursor < len(self._source):
            self.ingest(self._source[self._cursor])
            self._cursor += 1
            consumed += 1
        return consumed

    def query_range(self, left: int, right: int) -> RangeStats | None:
        """Query the active SegmentTree over [left, right) in O(log N)."""
        return self._tree.query(left, right)
