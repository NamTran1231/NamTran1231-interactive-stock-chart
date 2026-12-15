"""Unit tests for M4 ReplayController (append, replace, reject, restart, no future leak)."""

from math import isclose
import unittest

from src.algorithms.range_scan import scan_range
from src.core.candle import Candle
from src.core.replay import ReplayController
from src.core.synthetic_data import generate_synthetic_candles


class ReplayControllerTests(unittest.TestCase):
    def test_replay_never_exposes_future_candles_and_matches_scan(self):
        source = generate_synthetic_candles(25, seed=7)
        controller = ReplayController(source, buffer_capacity=5, start_in_replay=True)

        self.assertEqual(controller.cursor, 0)
        self.assertEqual(controller.active_candles, [])
        self.assertIsNone(controller.query_range(0, 0))

        for expected_len in range(1, len(source) + 1):
            consumed = controller.step(1)
            self.assertEqual(consumed, 1)
            self.assertEqual(len(controller.active_candles), expected_len)
            self.assertEqual(controller.active_candles[-1], source[expected_len - 1])

            # SegmentTree must match linear scan on active prefix only.
            tree_stats = controller.query_range(0, expected_len)
            scan_stats = scan_range(source[:expected_len], 0, expected_len)
            self.assertIsNotNone(tree_stats)
            self.assertEqual(tree_stats.min_low, scan_stats.min_low)
            self.assertEqual(tree_stats.max_high, scan_stats.max_high)
            self.assertTrue(isclose(tree_stats.volume_sum, scan_stats.volume_sum, rel_tol=1e-9))

            # RingBuffer retains the most recent min(expected_len, 5) candles.
            expected_buf = source[max(0, expected_len - 5):expected_len]
            self.assertEqual(controller.ring_buffer.get_all(), expected_buf)

        self.assertTrue(controller.is_finished)
        self.assertEqual(controller.step(1), 0)

    def test_ingest_append_replace_and_reject_without_rebuilding_tree(self):
        c1 = Candle(1000, 10.0, 12.0, 9.0, 11.0, 100.0)
        c2 = Candle(1060, 11.0, 15.0, 10.0, 14.0, 200.0)
        c2_updated = Candle(1060, 11.0, 18.0, 8.0, 16.0, 350.0)
        stale = Candle(1000, 10.0, 10.0, 10.0, 10.0, 50.0)

        controller = ReplayController([], buffer_capacity=3, start_in_replay=True)
        original_tree = controller.segment_tree

        self.assertEqual(controller.ingest(c1), "append")
        self.assertEqual(controller.ingest(c2), "append")
        self.assertEqual(controller.ingest(c2_updated), "replace")
        self.assertEqual(controller.ingest(stale), "rejected")

        # Same SegmentTree object mutated incrementally (no full rebuild).
        self.assertIs(controller.segment_tree, original_tree)
        self.assertEqual(len(controller.active_candles), 2)
        self.assertEqual(controller.active_candles[-1], c2_updated)

        stats = controller.query_range(0, 2)
        self.assertEqual(stats.min_low, 8.0)
        self.assertEqual(stats.max_high, 18.0)
        self.assertTrue(isclose(stats.volume_sum, 450.0))

        snap = controller.snapshot()
        self.assertEqual(snap.append_count, 2)
        self.assertEqual(snap.replace_count, 1)
        self.assertEqual(snap.rejected_count, 1)

    def test_restart_clears_active_state_and_preserves_source(self):
        source = generate_synthetic_candles(15, seed=99)
        controller = ReplayController(source, buffer_capacity=4, start_in_replay=True)
        controller.step(10)
        self.assertEqual(len(controller.active_candles), 10)
        self.assertTrue(controller.ring_buffer.is_full())

        controller.restart(initial_bars=3)
        self.assertEqual(len(controller.source_history), 15)
        self.assertEqual(controller.cursor, 3)
        self.assertEqual(len(controller.active_candles), 3)
        self.assertEqual(len(controller.ring_buffer.get_all()), 3)
        self.assertFalse(controller.ring_buffer.is_full())


if __name__ == "__main__":
    unittest.main()
