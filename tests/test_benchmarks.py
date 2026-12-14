"""Unit tests for M5 SegmentTree vs Range Scan benchmark harness."""

import unittest

from benchmarks.benchmark_queries import format_benchmark_table, run_benchmarks


class BenchmarkTests(unittest.TestCase):
    def test_benchmarks_match_oracle_and_format_table(self):
        rows = run_benchmarks(candle_counts=(100, 500), query_count=40, seed=42)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertTrue(row.all_matched)
            self.assertGreater(row.tree_build_ms, 0.0)
            self.assertGreater(row.tree_query_total_ms, 0.0)
            self.assertGreater(row.scan_query_total_ms, 0.0)
            self.assertGreater(row.speedup, 0.0)
        table = format_benchmark_table(rows)
        self.assertIn("MATCH", table)
        self.assertIn("500", table)


if __name__ == "__main__":
    unittest.main()
