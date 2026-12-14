"""Deterministic synthetic OHLCV dataset generator for demos and benchmarks."""

from random import Random

from src.core.candle import Candle


def generate_synthetic_candles(
    count: int,
    *,
    seed: int = 42,
    start_timestamp: int = 1704067200,
    interval_seconds: int = 60,
    start_price: float = 100.0,
) -> list[Candle]:
    """Generate a reproducible sequence of valid intraday OHLCV candles."""
    if type(count) is not int or count < 0:
        raise ValueError("count must be a non-negative integer")
    if type(interval_seconds) is not int or interval_seconds <= 0:
        raise ValueError("interval_seconds must be a positive integer")

    rng = Random(seed)
    candles: list[Candle] = []
    price = float(start_price)
    drift = 0.0

    for i in range(count):
        # Gentle mean-reverting random walk with occasional regime shifts.
        if i % 60 == 0:
            drift = rng.uniform(-0.18, 0.22)
        open_price = round(price, 2)
        delta = drift + rng.gauss(0.0, 0.65)
        close_price = round(max(1.0, open_price + delta), 2)
        wick_up = round(abs(rng.gauss(0.0, 0.45)), 2)
        wick_down = round(abs(rng.gauss(0.0, 0.45)), 2)
        high_price = round(max(open_price, close_price) + wick_up, 2)
        low_price = round(max(0.5, min(open_price, close_price) - wick_down), 2)
        volume = round(500.0 + abs(delta) * 900.0 + rng.uniform(50.0, 1200.0), 2)

        candles.append(
            Candle(
                timestamp=start_timestamp + i * interval_seconds,
                open=open_price,
                high=high_price,
                low=low_price,
                close=close_price,
                volume=volume,
            )
        )
        price = close_price

    return candles
