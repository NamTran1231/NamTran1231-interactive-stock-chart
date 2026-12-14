"""Affine world-to-screen coordinate transforms and cursor-anchored zoom math."""


def world_to_screen_x(
    slot: float,
    *,
    view_left: float,
    view_span: float,
    plot_left: float,
    plot_width: float,
) -> float:
    """Map a world candle-slot coordinate to a horizontal screen pixel."""
    if view_span <= 0 or plot_width <= 0:
        return plot_left
    return plot_left + (slot - view_left) * (plot_width / view_span)


def screen_to_world_x(
    screen_x: float,
    *,
    view_left: float,
    view_span: float,
    plot_left: float,
    plot_width: float,
) -> float:
    """Map a horizontal screen pixel back to a world candle-slot coordinate."""
    if view_span <= 0 or plot_width <= 0:
        return view_left
    return view_left + (screen_x - plot_left) / plot_width * view_span


def price_to_screen_y(
    price: float,
    *,
    low: float,
    high: float,
    plot_top: float,
    plot_height: float,
) -> float:
    """Map a price value to a vertical screen pixel, safely handling flat/extreme prices."""
    if plot_height <= 0:
        return plot_top
    span = high - low
    scale = max(abs(low), abs(high)) if span == float("inf") else 1.0
    if scale == 0.0:
        return plot_top + plot_height / 2.0
    scaled_high = high / scale
    scaled_span = scaled_high - low / scale
    if not scaled_span:
        return plot_top + plot_height / 2.0
    return plot_top + (scaled_high - price / scale) / scaled_span * plot_height


def zoom_viewport(
    *,
    view_left: float,
    view_span: float,
    total_count: int,
    anchor_fraction: float,
    wheel_steps: float,
    zoom_factor: float = 0.8,
) -> tuple[float, float]:
    """Compute new (view_left, view_span) preserving the world coordinate under the cursor."""
    if total_count <= 0:
        return 0.0, 0.0
    clamped_steps = max(-10.0, min(10.0, wheel_steps))
    anchor_world = view_left + anchor_fraction * view_span
    new_span = max(1.0, min(float(total_count), view_span * (zoom_factor ** clamped_steps)))
    raw_left = anchor_world - anchor_fraction * new_span
    new_left = max(0.0, min(raw_left, float(total_count) - new_span))
    return new_left, new_span
