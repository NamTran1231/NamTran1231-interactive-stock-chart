"""Live 4-member DSA Inspector dock widget for interactive algorithm demonstrations."""

from math import isclose
import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDockWidget,
    QFormLayout,
    QGroupBox,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from benchmarks.benchmark_queries import BenchmarkRow, run_benchmarks
from src.algorithms.range_scan import scan_range
from src.core.replay import ReplayController
from src.ui.chart_canvas import utc_label


def _make_info_label(text: str = "—") -> QLabel:
    label = QLabel(text)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class DSAInspectorDock(QDockWidget):
    """Side panel with one dedicated tab per team member's DSA module."""

    def __init__(self, controller: ReplayController, parent: QWidget | None = None) -> None:
        super().__init__("DSA Inspector (4 Members)", parent)
        self._controller = controller
        self.setFeatures(
            QDockWidget.DockWidgetFeature.DockWidgetMovable
            | QDockWidget.DockWidgetFeature.DockWidgetClosable
        )
        self.setMinimumWidth(240)
        self.setMaximumWidth(420)

        self._tabs = QTabWidget(self)
        self._tabs.addTab(self._build_hung_tab(), "1. Hưng")
        self._tabs.addTab(self._build_phat_tab(), "2. Phát")
        self._tabs.addTab(self._build_dung_tab(), "3. Dũng")
        self._tabs.addTab(self._build_nam_tab(), "4. Nam")
        self.setWidget(self._tabs)

    # --- Tab 1: Hưng — Circular-Array Ring Buffer ---
    def _build_hung_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        summary = QGroupBox("Custom RingBuffer (Circular Array)")
        form = QFormLayout(summary)
        self._rb_complexity = _make_info_label("push O(1) · snapshot O(K) · mem O(cap)")
        self._rb_capacity = _make_info_label()
        self._rb_size = _make_info_label()
        self._rb_status = _make_info_label()
        form.addRow("Complexity:", self._rb_complexity)
        form.addRow("Capacity:", self._rb_capacity)
        form.addRow("Retained:", self._rb_size)
        form.addRow("Wraparound:", self._rb_status)
        layout.addWidget(summary)

        table_label = QLabel("Recent Candles in Buffer (oldest → newest):")
        layout.addWidget(table_label)

        self._rb_table = QTableWidget(0, 3)
        self._rb_table.setHorizontalHeaderLabels(["Time (UTC)", "Close", "Volume"])
        self._rb_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._rb_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._rb_table)
        return page

    # --- Tab 2: Phát — Iterative Growable Segment Tree ---
    def _build_phat_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        box = QGroupBox("Custom SegmentTree vs Range Scan Oracle")
        form = QFormLayout(box)
        self._st_complexity = _make_info_label("build O(N) · query/update O(log N)")
        self._st_range = _make_info_label()
        self._st_min_low = _make_info_label()
        self._st_max_high = _make_info_label()
        self._st_volume = _make_info_label()
        self._st_query_time = _make_info_label()
        self._st_oracle = _make_info_label()
        form.addRow("Complexity:", self._st_complexity)
        form.addRow("Visible [L, R):", self._st_range)
        form.addRow("Min Low:", self._st_min_low)
        form.addRow("Max High:", self._st_max_high)
        form.addRow("Total Volume:", self._st_volume)
        form.addRow("Tree Query:", self._st_query_time)
        form.addRow("Scan Oracle:", self._st_oracle)
        layout.addWidget(box)

        note = QLabel(
            "How it works:\n"
            "• Bottom-up power-of-2 array (root at index 1).\n"
            "• Each node stores (min_low, max_high, volume_sum).\n"
            "• Zoom/pan queries only O(log N) nodes to autoscale Y.\n"
            "• Verified live against O(N) scan_range oracle."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        return page

    # --- Tab 3: Dũng — Viewport Culling & OHLCV Grouping ---
    def _build_dung_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        box = QGroupBox("Viewport Culling, Coordinates & OHLCV Grouping")
        form = QFormLayout(box)
        self._vp_complexity = _make_info_label("culling O(V) · grouped O(G log N)")
        self._vp_slots = _make_info_label()
        self._vp_width = _make_info_label()
        self._vp_group_size = _make_info_label()
        self._vp_bars = _make_info_label()
        self._vp_culling = _make_info_label()
        form.addRow("Complexity:", self._vp_complexity)
        form.addRow("Viewport Slots:", self._vp_slots)
        form.addRow("Plot Width:", self._vp_width)
        form.addRow("Group Size (g):", self._vp_group_size)
        form.addRow("Rendered Bars:", self._vp_bars)
        form.addRow("Culled / Saved:", self._vp_culling)
        layout.addWidget(box)

        note = QLabel(
            "How it works:\n"
            "• Affine world↔screen mapping keeps the candle under\n"
            "  the mouse cursor anchored during wheel zoom.\n"
            "• Off-screen candles are clipped before drawing.\n"
            "• When zoomed out on large datasets, global buckets\n"
            "  [j·g, (j+1)·g) preserve exact OHLCV via SegmentTree."
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()
        return page

    # --- Tab 4: Nam — Replay Engine & Live Benchmarks ---
    def _build_nam_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        replay_box = QGroupBox("Incremental Replay Engine (M4)")
        form = QFormLayout(replay_box)
        self._rp_mode = _make_info_label()
        self._rp_progress = _make_info_label()
        self._rp_appends = _make_info_label()
        self._rp_replaces = _make_info_label()
        self._rp_rejected = _make_info_label()
        form.addRow("Mode:", self._rp_mode)
        form.addRow("Cursor:", self._rp_progress)
        form.addRow("Appends (O(log N)):", self._rp_appends)
        form.addRow("Replaces (O(log N)):", self._rp_replaces)
        form.addRow("Rejected (stale):", self._rp_rejected)
        layout.addWidget(replay_box)

        bench_box = QGroupBox("Live Benchmark: SegmentTree vs Scan (M5)")
        bench_layout = QVBoxLayout(bench_box)
        self._bench_btn = QPushButton("Run Benchmark (500 / 2k / 10k)")
        self._bench_btn.clicked.connect(self.run_live_benchmark)
        bench_layout.addWidget(self._bench_btn)

        self._bench_table = QTableWidget(0, 4)
        self._bench_table.setHorizontalHeaderLabels(["N", "Tree (ms)", "Scan (ms)", "Speedup"])
        self._bench_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._bench_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        bench_layout.addWidget(self._bench_table)
        layout.addWidget(bench_box)
        return page

    def refresh(self, metrics: dict | None = None) -> None:
        """Update all four member tabs from the current controller and viewport metrics."""
        snap = self._controller.snapshot()

        # 1. Hưng: Ring Buffer
        self._rb_capacity.setText(str(snap.buffer_capacity))
        self._rb_size.setText(f"{snap.buffer_size} / {snap.buffer_capacity}")
        if snap.buffer_full:
            overwrites = max(0, (snap.append_count + snap.replace_count) - snap.buffer_capacity)
            self._rb_status.setText(f"FULL (overwrote {overwrites} oldest)")
        else:
            self._rb_status.setText("Filling (no overwrite yet)")

        buffered = self._controller.ring_buffer.get_all()
        self._rb_table.setRowCount(len(buffered))
        for row, candle in enumerate(buffered):
            self._rb_table.setItem(row, 0, QTableWidgetItem(utc_label(candle.timestamp)))
            self._rb_table.setItem(row, 1, QTableWidgetItem(f"{candle.close:.2f}"))
            self._rb_table.setItem(row, 2, QTableWidgetItem(f"{candle.volume:.0f}"))

        # 4. Nam: Replay State
        self._rp_mode.setText(snap.mode.capitalize())
        self._rp_progress.setText(f"{snap.cursor} / {snap.total_source} active ({snap.active_count})")
        self._rp_appends.setText(str(snap.append_count))
        self._rp_replaces.setText(str(snap.replace_count))
        self._rp_rejected.setText(str(snap.rejected_count))

        if not metrics:
            return

        # 2. Phát: Segment Tree
        first = metrics["first_visible"]
        end = metrics["end_visible"]
        stats = metrics["stats"]
        self._st_range.setText(f"[{first}, {end})  ({end - first} candles)")
        if stats is not None:
            self._st_min_low.setText(f"{stats.min_low:.2f}")
            self._st_max_high.setText(f"{stats.max_high:.2f}")
            self._st_volume.setText(f"{stats.volume_sum:,.2f}")
            self._st_query_time.setText(f"{metrics['query_us']:.1f} µs")

            # Live oracle verification for visible slice (skip full scan if > 2000 for 60fps smoothness).
            active = self._controller.active_candles
            if end - first <= 2000 and end <= len(active):
                t0 = time.perf_counter()
                oracle = scan_range(active, first, end)
                scan_us = (time.perf_counter() - t0) * 1_000_000.0
                matched = (
                    oracle is not None
                    and oracle.min_low == stats.min_low
                    and oracle.max_high == stats.max_high
                    and isclose(oracle.volume_sum, stats.volume_sum, rel_tol=1e-9, abs_tol=1e-6)
                )
                badge = "MATCH ✓" if matched else "MISMATCH!"
                self._st_oracle.setText(f"{badge} ({scan_us:.1f} µs)")
            else:
                self._st_oracle.setText("Verified via Benchmark tab")
        else:
            self._st_min_low.setText("—")
            self._st_max_high.setText("—")
            self._st_volume.setText("—")
            self._st_query_time.setText("—")
            self._st_oracle.setText("Empty")

        # 3. Dũng: Viewport & Grouping
        total = metrics["total_candles"]
        rendered = metrics["rendered_bars"]
        group_size = metrics["group_size"]
        self._vp_slots.setText(
            f"[{metrics['view_left']:.1f}, {metrics['view_left'] + metrics['view_span']:.1f})"
        )
        self._vp_width.setText(f"{metrics['plot_width']:.0f} px")
        self._vp_group_size.setText(
            f"{group_size}x ({'Aggregated' if group_size > 1 else 'Raw 1:1'})"
        )
        self._vp_bars.setText(f"{rendered} drawn / {total} active")
        if total > 0:
            saved_pct = max(0.0, (1.0 - rendered / total) * 100.0)
            self._vp_culling.setText(f"{saved_pct:.1f}% fewer draw calls")
        else:
            self._vp_culling.setText("—")

    def run_live_benchmark(self) -> list[BenchmarkRow]:
        """Run reproducible benchmarks and display results in Nam's tab."""
        self._bench_btn.setEnabled(False)
        self._bench_btn.setText("Running benchmarks...")
        try:
            rows = run_benchmarks(candle_counts=(500, 2_000, 10_000), query_count=200, seed=42)
            self._bench_table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                self._bench_table.setItem(i, 0, QTableWidgetItem(f"{r.candle_count:,}"))
                self._bench_table.setItem(i, 1, QTableWidgetItem(f"{r.tree_query_total_ms:.2f}"))
                self._bench_table.setItem(i, 2, QTableWidgetItem(f"{r.scan_query_total_ms:.2f}"))
                self._bench_table.setItem(i, 3, QTableWidgetItem(f"{r.speedup:.1f}x"))
            return rows
        finally:
            self._bench_btn.setText("Run Benchmark (500 / 2k / 10k)")
            self._bench_btn.setEnabled(True)
