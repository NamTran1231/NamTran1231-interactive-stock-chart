"""Interactive OHLCV candlestick chart with SegmentTree autoscale and dense grouping."""

from collections.abc import Sequence
from datetime import datetime, timezone
from math import ceil, floor
import time

from PyQt6.QtCore import QEvent, QLineF, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QMouseEvent, QPaintEvent, QPainter, QPen, QResizeEvent, QWheelEvent
from PyQt6.QtWidgets import QToolTip, QWidget

from src.algorithms.ohlcv_aggregator import (
    AggregatedCandle,
    aggregate_visible_candles,
    choose_group_size,
)
from src.algorithms.range_stats import RangeStats
from src.algorithms.segment_tree import SegmentTree
from src.core.candle import Candle
from src.core.coordinate_math import (
    price_to_screen_y,
    screen_to_world_x,
    world_to_screen_x,
    zoom_viewport,
)


def utc_label(timestamp: int, *, full: bool = False) -> str:
    try:
        dt = datetime.fromtimestamp(timestamp, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return f"{timestamp} s"
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC" if full else "%m-%d %H:%M")


class ChartCanvasWidget(QWidget):
    """QPainter candlestick canvas using SegmentTree autoscale and OHLCV aggregation."""

    view_updated = pyqtSignal(dict)

    def __init__(
        self,
        candles: Sequence[Candle],
        *,
        segment_tree: SegmentTree | None = None,
    ) -> None:
        super().__init__()
        self._candles: Sequence[Candle] = tuple(candles) if segment_tree is None else candles
        self._price_index = segment_tree if segment_tree is not None else SegmentTree(self._candles)
        # Viewport in world candle-slot coordinates.
        self._left = 0.0
        self._span = float(len(self._candles))
        self._drag_x: float | None = None
        self._last_group_size = 1
        self._last_rendered_bars: list[AggregatedCandle] = []
        self._last_visible_range: tuple[int, int] = (0, len(self._candles))
        self._last_stats: RangeStats | None = None
        self._last_query_us: float = 0.0
        self.setMouseTracking(True)

    @property
    def last_group_size(self) -> int:
        return self._last_group_size

    @property
    def last_visible_range(self) -> tuple[int, int]:
        return self._last_visible_range

    @property
    def last_stats(self) -> RangeStats | None:
        return self._last_stats

    def set_data(
        self,
        candles: Sequence[Candle],
        *,
        segment_tree: SegmentTree | None = None,
        reset_view: bool = True,
        follow_latest: bool = False,
    ) -> None:
        """Bind updated candles and SegmentTree without rebuilding when a tree is passed."""
        prev_count = len(self._candles)
        self._candles = tuple(candles) if segment_tree is None else candles
        self._price_index = segment_tree if segment_tree is not None else SegmentTree(self._candles)
        count = len(self._candles)

        if count == 0:
            self._left = 0.0
            self._span = 0.0
        elif reset_view or prev_count == 0:
            self._left = 0.0
            self._span = float(count)
        else:
            if follow_latest:
                # Keep current zoom span (or grow up to full view if not zoomed in)
                if self._span >= prev_count - 0.5:
                    self._span = float(count)
                    self._left = 0.0
                else:
                    self._span = min(self._span, float(count))
                    self._left = max(0.0, float(count) - self._span)
            else:
                self._span = max(1.0, min(self._span, float(count)))
                self._left = max(0.0, min(self._left, float(count) - self._span))

        self._clear_hover()
        self.update()
        self._emit_metrics()

    def reset_view(self) -> None:
        """Zoom out to show all active candles."""
        self._left = 0.0
        self._span = float(len(self._candles))
        self._clear_hover()
        self.update()
        self._emit_metrics()

    def _plot(self) -> QRectF:
        return QRectF(self.rect()).adjusted(16, 26, -108, -32)

    def _plot_fraction(self, position: QPointF) -> float | None:
        plot = self._plot()
        if (
            plot.isEmpty()
            or not plot.left() <= position.x() < plot.right()
            or not plot.top() <= position.y() < plot.bottom()
        ):
            return None
        return (position.x() - plot.left()) / plot.width()

    def _move_view(self, left: float) -> None:
        self._left = max(0.0, min(left, len(self._candles) - self._span))
        self._clear_hover()
        self.update()
        self._emit_metrics()

    def _clear_hover(self) -> None:
        if self.toolTip():
            self.setToolTip("")
            QToolTip.hideText()

    def _visible_bounds(self) -> tuple[int, int]:
        count = len(self._candles)
        if count == 0 or self._span <= 0:
            return 0, 0
        first = max(0, floor(self._left))
        end = min(count, ceil(self._left + self._span))
        return first, max(first, end)

    def _group_size_for_plot(self, plot_width: float) -> int:
        if self._span <= 150:
            return 1
        return choose_group_size(self._span, plot_width, min_candle_px=3.0)

    def _emit_metrics(self) -> None:
        first, end = self._visible_bounds()
        plot = self._plot()
        group_size = self._group_size_for_plot(plot.width())
        self._last_visible_range = (first, end)
        self._last_group_size = group_size
        self.view_updated.emit(
            {
                "total_candles": len(self._candles),
                "view_left": self._left,
                "view_span": self._span,
                "first_visible": first,
                "end_visible": end,
                "plot_width": plot.width(),
                "group_size": group_size,
                "rendered_bars": len(self._last_rendered_bars),
                "stats": self._last_stats,
                "query_us": self._last_query_us,
            }
        )

    def wheelEvent(self, event: QWheelEvent) -> None:
        fraction = self._plot_fraction(event.position())
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if not self._candles or fraction is None or not delta:
            event.ignore()
            return
        new_left, new_span = zoom_viewport(
            view_left=self._left,
            view_span=self._span,
            total_count=len(self._candles),
            anchor_fraction=fraction,
            wheel_steps=delta / 120.0,
        )
        self._span = new_span
        self._move_view(new_left)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._candles
            and self._plot_fraction(event.position()) is not None
        ):
            self._drag_x = event.position().x()
            self._clear_hover()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_x is not None and event.buttons() & Qt.MouseButton.LeftButton:
            x = event.position().x()
            plot = self._plot()
            if not plot.isEmpty():
                self._move_view(self._left + (self._drag_x - x) * self._span / plot.width())
            self._drag_x = x
            return
        self._drag_x = None

        fraction = self._plot_fraction(event.position())
        if fraction is None or not self._candles:
            self._clear_hover()
            return

        plot = self._plot()
        world_x = screen_to_world_x(
            event.position().x(),
            view_left=self._left,
            view_span=self._span,
            plot_left=plot.left(),
            plot_width=plot.width(),
        )
        index = floor(world_x)
        if not 0 <= index < len(self._candles):
            self._clear_hover()
            return

        group_size = self._group_size_for_plot(plot.width())
        if group_size > 1:
            group_idx = floor(index / group_size)
            start = group_idx * group_size
            stop = min((group_idx + 1) * group_size, len(self._candles))
            bars = aggregate_visible_candles(
                self._candles, start, stop, group_size, segment_tree=self._price_index
            )
            bar = bars[0]
            candle = bar.candle
            header = (
                f"Aggregated ({bar.count} candles: #{bar.start_index}–#{bar.end_index - 1})\n"
                f"{utc_label(candle.timestamp, full=True)}"
            )
        else:
            candle = self._candles[index]
            header = f"{utc_label(candle.timestamp, full=True)}  (#{index})"

        text = (
            f"{header}\n"
            f"Open {candle.open:g}  High {candle.high:g}\n"
            f"Low {candle.low:g}  Close {candle.close:g}\n"
            f"Volume {candle.volume:g}"
        )
        if self.toolTip() != text:
            self._clear_hover()
            self.setToolTip(text)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_x = None
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._clear_hover()
        super().leaveEvent(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._clear_hover()
        self._drag_x = None
        super().resizeEvent(event)
        self._emit_metrics()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        try:
            bg_color = QColor("#0f172a")
            axis_color = QColor("#94a3b8")
            axis_line_color = QColor("#334155")
            wick_color = QColor("#cbd5e1")
            rising_color = QColor("#10b981")
            falling_color = QColor("#ef4444")

            painter.fillRect(self.rect(), bg_color)
            painter.setPen(axis_color)
            if not self._candles:
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No candle data.")
                self._last_rendered_bars = []
                self._last_stats = None
                return

            plot = self._plot()
            if plot.isEmpty():
                return

            first, end = self._visible_bounds()
            t0 = time.perf_counter()
            stats = self._price_index.query(first, end)
            self._last_query_us = (time.perf_counter() - t0) * 1_000_000.0
            self._last_stats = stats
            self._last_visible_range = (first, end)
            if stats is None:
                return

            low, high = stats.min_low, stats.max_high

            def price_y(price: float) -> float:
                return price_to_screen_y(
                    price,
                    low=low,
                    high=high,
                    plot_top=plot.top(),
                    plot_height=plot.height(),
                )

            def slot_x(slot: float) -> float:
                return world_to_screen_x(
                    slot,
                    view_left=self._left,
                    view_span=self._span,
                    plot_left=plot.left(),
                    plot_width=plot.width(),
                )

            group_size = self._group_size_for_plot(plot.width())
            self._last_group_size = group_size
            bars = aggregate_visible_candles(
                self._candles,
                first,
                end,
                group_size,
                segment_tree=self._price_index,
            )
            self._last_rendered_bars = bars

            metrics = painter.fontMetrics()
            painter.setPen(axis_color)
            header_text = "Time (UTC)"
            if group_size > 1:
                header_text += f"  ·  OHLCV Grouping: {group_size}x ({len(bars)} bars)"
            painter.drawText(QPointF(plot.left(), plot.top() - 7), header_text)

            painter.setPen(QPen(axis_line_color, 1.0))
            painter.drawLine(QLineF(plot.topRight(), plot.bottomRight()))
            painter.drawLine(QLineF(plot.bottomLeft(), plot.bottomRight()))

            painter.setPen(axis_color)
            for price in ((low,) if high == low else (high, low)):
                y = price_y(price)
                painter.drawLine(QLineF(plot.right(), y, plot.right() + 4, y))
                label = f"{price:.2f}"
                if metrics.horizontalAdvance(label) > 94:
                    label = f"{price:.6g}"
                painter.drawText(QPointF(plot.right() + 8, y + metrics.ascent() / 2), label)

            last_label_right = plot.left() - 8
            for index in sorted({first, (first + end - 1) // 2, end - 1}):
                label = utc_label(self._candles[index].timestamp)
                width = metrics.horizontalAdvance(label)
                if width > plot.width():
                    continue
                x = max(plot.left(), min(slot_x(index + 0.5) - width / 2, plot.right() - width))
                if x >= last_label_right + 8:
                    painter.drawText(QPointF(x, plot.bottom() + metrics.ascent() + 7), label)
                    last_label_right = x + width

            spacing = plot.width() / self._span
            effective_spacing = spacing * group_size
            body_width = max(1.0, min(30.0, effective_spacing * 0.65))

            painter.setClipRect(plot)
            for bar in bars:
                candle = bar.candle
                x = slot_x(bar.center_slot)
                is_rising = candle.close >= candle.open
                color = rising_color if is_rising else falling_color
                painter.setPen(wick_color)
                painter.drawLine(QLineF(x, price_y(candle.high), x, price_y(candle.low)))
                open_y = price_y(candle.open)
                close_y = price_y(candle.close)
                body = QRectF(
                    x - body_width / 2.0,
                    min(open_y, close_y),
                    body_width,
                    max(1.0, abs(open_y - close_y)),
                )
                painter.fillRect(body, color)

            # Notify inspector after paint updates stats/bars.
            self.view_updated.emit(
                {
                    "total_candles": len(self._candles),
                    "view_left": self._left,
                    "view_span": self._span,
                    "first_visible": first,
                    "end_visible": end,
                    "plot_width": plot.width(),
                    "group_size": group_size,
                    "rendered_bars": len(bars),
                    "stats": stats,
                    "query_us": self._last_query_us,
                }
            )
        finally:
            painter.end()
