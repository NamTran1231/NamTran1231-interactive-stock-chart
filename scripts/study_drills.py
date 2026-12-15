"""Interactive DSA study drills for Hưng, Phát, Dũng, and Nam (stdlib only).

Usage:
    python3 -m scripts.study_drills --member hung
    python3 -m scripts.study_drills --member phat
    python3 -m scripts.study_drills --member dung
    python3 -m scripts.study_drills --member nam
    python3 -m scripts.study_drills --check-all
"""

import argparse
from math import isclose

from benchmarks.benchmark_queries import format_benchmark_table, run_benchmarks
from src.algorithms.ohlcv_aggregator import aggregate_visible_candles, choose_group_size
from src.algorithms.range_scan import scan_range
from src.algorithms.segment_tree import SegmentTree
from src.core.candle import Candle
from src.core.coordinate_math import screen_to_world_x, world_to_screen_x, zoom_viewport
from src.core.csv_loader import load_candles
from src.core.replay import ReplayController
from src.core.ring_buffer import RingBuffer


def _pause(interactive: bool, prompt: str) -> None:
    if interactive:
        input(f"\n[Press Enter to reveal] {prompt} ")


def drill_hung(interactive: bool = True) -> None:
    print("=== DRILL 1: HƯNG — CSV Loader & Circular-Array RingBuffer ===")
    candles = load_candles("tests/fixtures/candles_valid.csv")
    print(f"Loaded {len(candles)} validated candles from tests/fixtures/candles_valid.csv.")
    print(f"First ts={candles[0].timestamp}, Last ts={candles[-1].timestamp}")

    buf = RingBuffer(capacity=3)
    print("\nExercise: RingBuffer(capacity=3), push candles with close = 10, 20, 30, 40, 50.")
    _pause(interactive, "Predict get_all() closes, _next, and _size after all 5 pushes")

    for i, close in enumerate((10.0, 20.0, 30.0, 40.0, 50.0), start=1):
        c = Candle(1000 + i * 60, close, close, close, close, 100.0)
        buf.push(c)
        closes = [x.close for x in buf.get_all()]
        print(f"  After push({close:g}): get_all()={closes}  is_full={buf.is_full()}")

    assert [x.close for x in buf.get_all()] == [30.0, 40.0, 50.0]
    assert buf.is_full() is True
    print("✓ Verified: O(1) push with modular wraparound preserves [30, 40, 50].")


def drill_phat(interactive: bool = True) -> None:
    print("=== DRILL 2: PHÁT — Iterative Growable SegmentTree vs Scan Oracle ===")
    sample = [
        Candle(1000, 11, 15, 10, 12, 100),
        Candle(1060, 10, 12, 8, 9, 200),
        Candle(1120, 12, 19, 11, 18, 150),
        Candle(1180, 13, 14, 9, 10, 50),
        Candle(1240, 14, 16, 12, 15, 300),
    ]
    tree = SegmentTree(sample)
    print("5 candles: (low, high, vol) = (10,15,100), (8,12,200), (11,19,150), (9,14,50), (12,16,300)")
    _pause(interactive, "Predict tree.query(1, 4) -> (min_low, max_high, volume_sum)")

    stats = tree.query(1, 4)
    oracle = scan_range(sample, 1, 4)
    print(f"  SegmentTree.query(1, 4) = {stats}")
    print(f"  scan_range oracle(1, 4) = {oracle}")
    assert stats == oracle
    assert stats.min_low == 8 and stats.max_high == 19 and stats.volume_sum == 400.0

    _pause(interactive, "Now update index 2 to low=5, high=25, vol=500 -> predict query(1, 4)")
    tree.update(2, Candle(1120, 12, 25, 5, 18, 500))
    updated = tree.query(1, 4)
    print(f"  After O(log N) update(2, ...): query(1, 4) = {updated}")
    assert updated.min_low == 5 and updated.max_high == 25 and updated.volume_sum == 750.0
    print("✓ Verified: Iterative SegmentTree query and point update match oracle.")


def drill_dung(interactive: bool = True) -> None:
    print("=== DRILL 3: DŨNG — Coordinate Math & OHLCV Bucket Aggregation ===")
    print("Zoom exercise: N=500, view_left=20, view_span=100, anchor=0.5, wheel_steps=+1 (factor=0.8)")
    _pause(interactive, "Predict new_left and new_span")

    new_left, new_span = zoom_viewport(
        view_left=20.0,
        view_span=100.0,
        total_count=500,
        anchor_fraction=0.5,
        wheel_steps=1.0,
        zoom_factor=0.8,
    )
    print(f"  Result: new_left={new_left:.1f}, new_span={new_span:.1f}")
    assert isclose(new_left, 30.0) and isclose(new_span, 80.0)
    assert isclose(new_left + 0.5 * new_span, 70.0)

    sx = world_to_screen_x(70.0, view_left=new_left, view_span=new_span, plot_left=10.0, plot_width=400.0)
    wx = screen_to_world_x(sx, view_left=new_left, view_span=new_span, plot_left=10.0, plot_width=400.0)
    assert isclose(wx, 70.0)

    candles = load_candles("tests/fixtures/candles_valid.csv")
    tree = SegmentTree(candles)
    print("\nGrouping exercise: 12 candles from candles_valid.csv with group_size=5.")
    _pause(interactive, "Predict how many buckets and the index range of each bucket")

    bars = aggregate_visible_candles(candles, 0, len(candles), 5, segment_tree=tree)
    for idx, bar in enumerate(bars):
        print(
            f"  Bucket {idx}: [{bar.start_index}, {bar.end_index}) ({bar.count} candles) -> "
            f"O={bar.candle.open:g} H={bar.candle.high:g} L={bar.candle.low:g} "
            f"C={bar.candle.close:g} V={bar.candle.volume:g}"
        )
    assert len(bars) == 3 and [b.count for b in bars] == [5, 5, 2]
    assert choose_group_size(2000, 800, min_candle_px=4.0) == 10
    print("✓ Verified: Cursor-anchored zoom and O(G log N) OHLCV bucketing.")


def drill_nam(interactive: bool = True) -> None:
    print("=== DRILL 4: NAM — Incremental ReplayController & Benchmarks ===")
    c1 = Candle(1000, 10, 12, 9, 11, 100)
    c2 = Candle(1060, 11, 15, 10, 14, 200)
    c2_upd = Candle(1060, 11, 18, 8, 16, 350)
    c_old = Candle(1000, 10, 99, 1, 10, 50)

    ctrl = ReplayController([], buffer_capacity=2, start_in_replay=True)
    print("Events: c1(ts=1000), c2(ts=1060), c2_upd(ts=1060), c_old(ts=1000)")
    _pause(interactive, "Predict the 4 ingest actions and final query_range(0, 2)")

    actions = [ctrl.ingest(c) for c in (c1, c2, c2_upd, c_old)]
    stats = ctrl.query_range(0, 2)
    print(f"  Actions: {actions}")
    print(f"  Final query_range(0, 2): {stats}")
    print(f"  Snapshot: {ctrl.snapshot()}")
    assert actions == ["append", "append", "replace", "rejected"]
    assert stats.min_low == 8 and stats.max_high == 18 and stats.volume_sum == 450.0

    _pause(interactive, "Run quick benchmark (N=500, 2000) to compare SegmentTree vs Scan")
    rows = run_benchmarks(candle_counts=(500, 2_000), query_count=100, seed=42)
    print(format_benchmark_table(rows))
    assert all(r.all_matched for r in rows)
    print("✓ Verified: ReplayController state machine and benchmark oracle agreement.")


DRILLS = {
    "hung": drill_hung,
    "phat": drill_phat,
    "dung": drill_dung,
    "nam": drill_nam,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Interactive DSA study drills for the 4 team members.")
    parser.add_argument("--member", choices=list(DRILLS.keys()), help="Run interactive drill for one member")
    parser.add_argument("--check-all", action="store_true", help="Non-interactively verify all 4 drills")
    args = parser.parse_args(argv)

    if args.check_all:
        for fn in DRILLS.values():
            fn(interactive=False)
            print()
        print("All 4 member drills verified successfully.")
        return 0

    if args.member:
        DRILLS[args.member](interactive=True)
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
