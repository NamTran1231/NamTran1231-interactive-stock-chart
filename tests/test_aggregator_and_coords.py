"""Unit tests for M5 coordinate math and dense OHLCV aggregation."""

from math import isclose
import unittest

from src.algorithms.ohlcv_aggregator import aggregate_visible_candles, choose_group_size
from src.algorithms.segment_tree import SegmentTree
from src.core.coordinate_math import (
    price_to_screen_y,
    screen_to_world_x,
    world_to_screen_x,
    zoom_viewport,
)
from src.core.synthetic_data import generate_synthetic_candles


class CoordinateMathTests(unittest.TestCase):
    def test_world_screen_round_trip(self):
        for slot in (0.0, 12.5, 99.9):
            sx = world_to_screen_x(slot, view_left=10.0, view_span=50.0, plot_left=20.0, plot_width=500.0)
            wx = screen_to_world_x(sx, view_left=10.0, view_span=50.0, plot_left=20.0, plot_width=500.0)
            self.assertTrue(isclose(wx, slot, rel_tol=1e-9, abs_tol=1e-9))

    def test_cursor_anchored_zoom_preserves_anchor_world_coordinate(self):
        anchor_fraction = 0.37
        old_left, old_span = 20.0, 100.0
        old_world = old_left + anchor_fraction * old_span

        new_left, new_span = zoom_viewport(
            view_left=old_left,
            view_span=old_span,
            total_count=500,
            anchor_fraction=anchor_fraction,
            wheel_steps=3.0,
        )
        new_world = new_left + anchor_fraction * new_span
        self.assertLess(new_span, old_span)
        self.assertTrue(isclose(old_world, new_world, rel_tol=1e-9, abs_tol=1e-9))

    def test_price_to_screen_y_handles_flat_prices(self):
        y = price_to_screen_y(100.0, low=100.0, high=100.0, plot_top=10.0, plot_height=200.0)
        self.assertEqual(y, 110.0)


class OhlcvAggregatorTests(unittest.TestCase):
    def test_choose_group_size(self):
        self.assertEqual(choose_group_size(100, 800, min_candle_px=4.0), 1)
        self.assertEqual(choose_group_size(2000, 800, min_candle_px=4.0), 10)
        self.assertEqual(choose_group_size(0, 800), 1)

    def test_ohlcv_grouping_preserves_semantics_and_matches_tree_vs_scan(self):
        candles = generate_synthetic_candles(53, seed=11)
        tree = SegmentTree(candles)

        grouped_tree = aggregate_visible_candles(candles, 0, 53, 5, segment_tree=tree)
        grouped_scan = aggregate_visible_candles(candles, 0, 53, 5, segment_tree=None)

        # 53 candles with group size 5 -> 11 groups (last group has 3 candles)
        self.assertEqual(len(grouped_tree), 11)
        self.assertEqual(len(grouped_scan), 11)
        self.assertEqual(grouped_tree[-1].count, 3)

        for g_tree, g_scan in zip(grouped_tree, grouped_scan):
            self.assertEqual(g_tree.start_index, g_scan.start_index)
            self.assertEqual(g_tree.end_index, g_scan.end_index)
            raw_slice = candles[g_tree.start_index:g_tree.end_index]

            self.assertEqual(g_tree.candle.timestamp, raw_slice[0].timestamp)
            self.assertEqual(g_tree.candle.open, raw_slice[0].open)
            self.assertEqual(g_tree.candle.close, raw_slice[-1].close)
            self.assertEqual(g_tree.candle.high, max(c.high for c in raw_slice))
            self.assertEqual(g_tree.candle.low, min(c.low for c in raw_slice))
            self.assertTrue(
                isclose(g_tree.candle.volume, sum(c.volume for c in raw_slice), rel_tol=1e-9)
            )
            self.assertEqual(g_tree.candle.high, g_scan.candle.high)
            self.assertEqual(g_tree.candle.low, g_scan.candle.low)


if __name__ == "__main__":
    unittest.main()
