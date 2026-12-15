"""Application shell owned by Nam; integrates ChartCanvasWidget, ReplayController, and DSAInspector."""

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QResizeEvent
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QToolBar,
)

from src.core.candle import Candle
from src.core.csv_loader import load_candles
from src.core.replay import ReplayController
from src.core.synthetic_data import generate_synthetic_candles
from src.ui.chart_canvas import ChartCanvasWidget
from src.ui.dsa_inspector import DSAInspectorDock

REPO_ROOT = Path(__file__).resolve().parents[2]

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-size: 12px;
}
QToolBar {
    background-color: #1e293b;
    border-bottom: 1px solid #334155;
    spacing: 6px;
    padding: 4px 8px;
}
QToolButton, QPushButton {
    background-color: #334155;
    color: #f8fafc;
    border: 1px solid #475569;
    border-radius: 4px;
    padding: 4px 10px;
}
QToolButton:hover, QPushButton:hover {
    background-color: #475569;
}
QToolButton:checked {
    background-color: #0284c7;
    border-color: #38bdf8;
}
QComboBox {
    background-color: #334155;
    color: #f8fafc;
    border: 1px solid #475569;
    border-radius: 4px;
    padding: 3px 8px;
}
QDockWidget::title {
    background-color: #1e293b;
    padding: 6px;
    font-weight: bold;
}
QTabWidget::pane {
    border: 1px solid #334155;
}
QTabBar::tab {
    background-color: #1e293b;
    color: #cbd5e1;
    padding: 6px 8px;
    border: 1px solid #334155;
}
QTabBar::tab:selected {
    background-color: #0284c7;
    color: #ffffff;
}
QGroupBox {
    border: 1px solid #334155;
    border-radius: 6px;
    margin-top: 8px;
    padding-top: 10px;
    font-weight: bold;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    color: #38bdf8;
}
QTableWidget {
    background-color: #0b1220;
    gridline-color: #1e293b;
    border: 1px solid #334155;
}
QHeaderView::section {
    background-color: #1e293b;
    color: #cbd5e1;
    border: 1px solid #334155;
    padding: 4px;
}
QStatusBar {
    background-color: #1e293b;
    color: #cbd5e1;
    border-top: 1px solid #334155;
}
"""

SPEED_INTERVALS_MS: dict[str, int] = {
    "0.5x": 800,
    "1x": 400,
    "2x": 200,
    "5x": 80,
    "10x": 30,
}


class MainWindow(QMainWindow):
    def __init__(self, *, candles: list[Candle] | None = None) -> None:
        super().__init__()
        self.setWindowTitle("Stock Chart — DSA Engine")
        self.resize(1240, 720)
        self.setStyleSheet(DARK_STYLESHEET)

        self.candles = tuple(candles) if candles is not None else ()
        # No CSV means demo mode; an explicitly empty CSV remains empty.
        chart_candles = (
            self.candles
            if candles is not None
            else (
                Candle(
                    timestamp=1704067200,
                    open=100.0,
                    high=105.0,
                    low=98.0,
                    close=103.0,
                    volume=1000.0,
                ),
            )
        )

        self.controller = ReplayController(chart_candles, buffer_capacity=20, start_in_replay=False)
        self.canvas = ChartCanvasWidget(
            self.controller.active_candles,
            segment_tree=self.controller.segment_tree,
        )
        self.setCentralWidget(self.canvas)

        self.inspector = DSAInspectorDock(self.controller, self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.inspector)
        self._auto_hid_inspector = False

        self._timer = QTimer(self)
        self._timer.setInterval(SPEED_INTERVALS_MS["1x"])
        self._timer.timeout.connect(self._on_replay_tick)

        self._build_toolbar()
        self.canvas.view_updated.connect(self.inspector.refresh)
        self.inspector.refresh()

        if candles is not None:
            self.statusBar().showMessage(f"Loaded {len(self.candles)} candles.")
        else:
            self.statusBar().showMessage("Demo mode — load a CSV or choose a built-in dataset.")

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Controls", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        open_action = QAction("Open CSV…", self)
        open_action.triggered.connect(self._open_csv_dialog)
        toolbar.addAction(open_action)

        toolbar.addWidget(QLabel("  Dataset: "))
        self._dataset_combo = QComboBox(self)
        self._dataset_combo.addItems(
            [
                "Current",
                "Fixture (12)",
                "Fixture (100)",
                "Synthetic (2,000)",
                "Synthetic (10,000)",
            ]
        )
        self._dataset_combo.currentTextChanged.connect(self._on_dataset_selected)
        toolbar.addWidget(self._dataset_combo)

        toolbar.addSeparator()

        self._replay_mode_action = QAction("Replay Mode", self)
        self._replay_mode_action.setCheckable(True)
        self._replay_mode_action.toggled.connect(self._on_toggle_replay_mode)
        toolbar.addAction(self._replay_mode_action)

        self._play_action = QAction("Play", self)
        self._play_action.triggered.connect(self._toggle_play_pause)
        toolbar.addAction(self._play_action)

        self._step_action = QAction("Step +1", self)
        self._step_action.triggered.connect(self._step_once)
        toolbar.addAction(self._step_action)

        self._restart_action = QAction("Restart", self)
        self._restart_action.triggered.connect(self._restart_replay)
        toolbar.addAction(self._restart_action)

        toolbar.addWidget(QLabel("  Speed: "))
        self._speed_combo = QComboBox(self)
        self._speed_combo.addItems(list(SPEED_INTERVALS_MS.keys()))
        self._speed_combo.setCurrentText("1x")
        self._speed_combo.currentTextChanged.connect(self._on_speed_changed)
        toolbar.addWidget(self._speed_combo)

        toolbar.addSeparator()

        self._update_tick_action = QAction("Live Update", self)
        self._update_tick_action.setToolTip(
            "Demonstrate same-timestamp replacement (O(log N) SegmentTree.update)"
        )
        self._update_tick_action.triggered.connect(self._simulate_same_timestamp_update)
        toolbar.addAction(self._update_tick_action)

        self._stale_tick_action = QAction("Stale Tick", self)
        self._stale_tick_action.setToolTip(
            "Demonstrate out-of-order candle rejection without mutating state"
        )
        self._stale_tick_action.triggered.connect(self._simulate_stale_candle)
        toolbar.addAction(self._stale_tick_action)

        toolbar.addSeparator()

        reset_view_action = QAction("Reset View", self)
        reset_view_action.triggered.connect(self.canvas.reset_view)
        toolbar.addAction(reset_view_action)

        toggle_inspector_action = self.inspector.toggleViewAction()
        toggle_inspector_action.setText("DSA Inspector")
        toolbar.addAction(toggle_inspector_action)

    def _stop_timer(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self._play_action.setText("Play")

    def _load_dataset(self, new_candles: list[Candle], label: str) -> None:
        self._stop_timer()
        self.candles = tuple(new_candles)
        in_replay = self._replay_mode_action.isChecked()
        self.controller.set_source(self.candles, start_in_replay=in_replay)
        if in_replay and self.candles:
            self.controller.step(min(10, len(self.candles)))
        self.canvas.set_data(
            self.controller.active_candles,
            segment_tree=self.controller.segment_tree,
            reset_view=True,
        )
        self.statusBar().showMessage(f"Loaded {len(self.candles)} candles ({label}).")

    def _open_csv_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open OHLCV CSV",
            str(REPO_ROOT / "tests" / "fixtures"),
            "CSV Files (*.csv);;All Files (*)",
        )
        if not path:
            return
        try:
            loaded = load_candles(path)
        except (OSError, ValueError) as error:
            QMessageBox.critical(self, "CSV Load Error", str(error))
            return
        self._dataset_combo.blockSignals(True)
        self._dataset_combo.setCurrentText("Current")
        self._dataset_combo.blockSignals(False)
        self._load_dataset(loaded, Path(path).name)

    def _on_dataset_selected(self, label: str) -> None:
        if label == "Current":
            return
        if label == "Fixture (12)":
            data = load_candles(str(REPO_ROOT / "tests" / "fixtures" / "candles_valid.csv"))
        elif label == "Fixture (100)":
            data = load_candles(str(REPO_ROOT / "tests" / "fixtures" / "candles_m2_100.csv"))
        elif label == "Synthetic (2,000)":
            data = generate_synthetic_candles(2_000, seed=42)
        elif label == "Synthetic (10,000)":
            data = generate_synthetic_candles(10_000, seed=42)
        else:
            return
        self._load_dataset(data, label)

    def _on_toggle_replay_mode(self, enabled: bool) -> None:
        self._stop_timer()
        if enabled:
            initial = min(10, len(self.controller.source_history))
            self.controller.restart(initial_bars=initial)
            self.canvas.set_data(
                self.controller.active_candles,
                segment_tree=self.controller.segment_tree,
                reset_view=True,
            )
            self.statusBar().showMessage(
                f"Replay mode: {self.controller.cursor}/{len(self.controller.source_history)} candles revealed."
            )
        else:
            self.controller.load_all()
            self.canvas.set_data(
                self.controller.active_candles,
                segment_tree=self.controller.segment_tree,
                reset_view=True,
            )
            self.statusBar().showMessage(
                f"Historical mode: showing all {len(self.controller.active_candles)} candles."
            )

    def _toggle_play_pause(self) -> None:
        if not self._replay_mode_action.isChecked():
            self._replay_mode_action.setChecked(True)
        if self._timer.isActive():
            self._stop_timer()
            self.statusBar().showMessage("Replay paused.")
        else:
            if self.controller.is_finished:
                self.controller.restart(initial_bars=1 if self.controller.source_history else 0)
                self.canvas.set_data(
                    self.controller.active_candles,
                    segment_tree=self.controller.segment_tree,
                    reset_view=True,
                )
            self._timer.start()
            self._play_action.setText("Pause")
            self.statusBar().showMessage("Replay playing…")

    def _step_once(self) -> None:
        if not self._replay_mode_action.isChecked():
            self._replay_mode_action.setChecked(True)
        self._stop_timer()
        self._advance_replay()

    def _restart_replay(self) -> None:
        self._stop_timer()
        if not self._replay_mode_action.isChecked():
            self._replay_mode_action.setChecked(True)
            return
        initial = min(5, len(self.controller.source_history))
        self.controller.restart(initial_bars=initial)
        self.canvas.set_data(
            self.controller.active_candles,
            segment_tree=self.controller.segment_tree,
            reset_view=True,
        )
        self.statusBar().showMessage(
            f"Replay restarted at {self.controller.cursor}/{len(self.controller.source_history)}."
        )

    def _on_speed_changed(self, speed_label: str) -> None:
        interval = SPEED_INTERVALS_MS.get(speed_label, 400)
        self._timer.setInterval(interval)

    def _on_replay_tick(self) -> None:
        if not self._advance_replay():
            self._stop_timer()
            self.statusBar().showMessage("Replay finished.")

    def _advance_replay(self) -> bool:
        consumed = self.controller.step(1)
        if consumed == 0:
            return False
        self.canvas.set_data(
            self.controller.active_candles,
            segment_tree=self.controller.segment_tree,
            reset_view=False,
            follow_latest=True,
        )
        snap = self.controller.snapshot()
        self.statusBar().showMessage(
            f"Replay: {snap.cursor}/{snap.total_source} candles | "
            f"Buffer: {snap.buffer_size}/{snap.buffer_capacity}"
        )
        return not self.controller.is_finished

    def _simulate_same_timestamp_update(self) -> None:
        if not self.controller.active_candles:
            self.statusBar().showMessage("No active candle to update.")
            return
        latest = self.controller.active_candles[-1]
        bump = max(0.5, round((latest.high - latest.low) * 0.25, 2) or 1.0)
        updated = Candle(
            timestamp=latest.timestamp,
            open=latest.open,
            high=round(latest.high + bump, 2),
            low=latest.low,
            close=round(latest.high + bump * 0.6, 2),
            volume=round(latest.volume + 250.0, 2),
        )
        action = self.controller.ingest(updated)
        self.canvas.set_data(
            self.controller.active_candles,
            segment_tree=self.controller.segment_tree,
            reset_view=False,
            follow_latest=False,
        )
        self.statusBar().showMessage(
            f"Ingest result: '{action}' (same timestamp -> O(log N) SegmentTree.update)."
        )

    def _simulate_stale_candle(self) -> None:
        if not self.controller.active_candles:
            self.statusBar().showMessage("No active candle for stale-tick demo.")
            return
        latest = self.controller.active_candles[-1]
        stale = Candle(
            timestamp=latest.timestamp - 60,
            open=latest.open,
            high=latest.high,
            low=latest.low,
            close=latest.close,
            volume=latest.volume,
        )
        action = self.controller.ingest(stale)
        self.inspector.refresh()
        self.statusBar().showMessage(
            f"Ingest result: '{action}' (older timestamp rejected; total rejected: "
            f"{self.controller.snapshot().rejected_count})."
        )

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if event.size().width() < 760:
            if not self.inspector.isHidden():
                self.inspector.hide()
                self._auto_hid_inspector = True
        elif self._auto_hid_inspector:
            self.inspector.show()
            self._auto_hid_inspector = False
