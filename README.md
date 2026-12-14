# Interactive Stock Chart Engine — DSA Project

A university project for four students: build an OHLCV candlestick application with **Python + PyQt6/QPainter**, custom data structures, correctness tests, complexity arguments, and reproducible measurements.

## Current status

**M0–M5 complete (60 passing tests, including all PyQt6 GUI tests).**

- **M1 (Hưng & Nam):** Immutable validated `Candle` model, CSV loader with line-specific errors, synthetic fixtures, and CLI summary.
- **M2 (Dũng & Nam):** PyQt6/QPainter interactive candlestick chart with UTC/price axes, cursor-anchored zoom, pan, hover tooltips, and viewport clipping.
- **M3 (Hưng, Phát & Dũng):** Custom circular-array `RingBuffer` (`O(1)` push, `O(K)` snapshot) and custom growable iterative `SegmentTree` (`O(N)` build, `O(log N)` query/update, amortized `O(log N)` append) verified against the `scan_range` oracle.
- **M4 (Nam, Hưng & Phát):** Deterministic `ReplayController` with Play/Pause/Step/Restart/Speed controls, incremental append/same-timestamp replace/stale rejection, and live `RingBuffer` integration.
- **M5 (Dũng, Nam & Team):** Global-bucket dense OHLCV aggregation (`O(G log N)` via `SegmentTree`), reproducible Segment Tree vs. Linear Scan benchmarks (~40x speedup at 10,000 candles), a **4-Member DSA Inspector** dock in the UI, and a [4-member presentation guide](docs/presentation_guide.md).

## First-release scope

- One instrument and one intraday input timeframe; timestamps are UTC Unix seconds.
- A Qt-independent Candle model, validated CSV input, and a CLI summary.
- Custom candlesticks, axes, pan/zoom/hover, and visible-range clipping.
- A **custom Segment Tree** for minimum low, maximum high, and total volume over `[left, right)`.
- A **custom circular-array Ring Buffer** for bounded recent retention, separate from full history.
- Offline replay with play/pause, restart, and speed control. Simulation is not a live market feed.
- Correctness tests and reproducible comparisons against baselines.

Dense candle views will use OHLCV aggregation: first open, maximum high, minimum low, last close, and summed volume. LTTB is not a substitute for candle aggregation.

## M0–M6 roadmap

| Milestone | Main deliverable |
| --- | --- |
| M0 | Consistent documentation and contracts |
| M1 | Candle model, CSV loader, and CLI summary |
| M2 | A small interactive chart with approximately 100 candles |
| M3 | Custom Ring Buffer/Segment Tree integrated into working features |
| M4 | Replay and incremental updates |
| M5 | OHLCV grouping, benchmarks, and analysis |
| M6 | Optional extensions |

Test throughout development. A small GUI belongs to the first release rather than being a final bonus. See [ROADMAP.md](ROADMAP.md) for dependencies, owners, and acceptance criteria.

## Optional work

Real trade feeds, trade-to-candle construction, multiple instruments/timeframes, Quadtree, LTTB for a close-price line, undo/redo, rolling-window analytics, and advanced caching. **Restore any feature the course rubric explicitly requires.** The rubric and submission deadline have not been provided.

## Setup and usage

M1 requires Python 3.10+ and the standard library. **No pip installation, Qt, or pandas is needed for these CLI commands and tests.** Open a terminal at the repository root containing README.md and src/. Use `python3` instead of `python` if required by your system.

An optional virtual environment:

```bash
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Linux/macOS or `.venv\Scripts\Activate.ps1` in Windows PowerShell. Alternatively, run the commands with your installed Python directly.

```bash
python -m src.main_cli
python -m src.main_cli tests/fixtures/candles_valid.csv
python -m src.main_cli tests/fixtures/candles_valid.csv --limit 0
python -m unittest discover -s tests -v
```

Without a path, the CLI uses three demo candles. The CSV fixture contains 12 synthetic candles; the default preview shows 10 rows. Use `--limit 0` to show all rows or `--limit 2` to show two. **Statistics always use the entire dataset**, regardless of the preview limit:

```text
Candle count: 12
First timestamp (UTC Unix seconds): 1704067200
Last timestamp (UTC Unix seconds): 1704067860
Min low: 98.00
Max high: 113.00
Total volume: 13600.00
```

CSV input must be UTF-8 with the header `timestamp,open,high,low,close,volume`; see the [contracts](docs/interfaces.md). Empty/header-only files display `No candle data.` A single candle still has a summary. Invalid data, missing files, and encoding errors report to stderr with exit status 1. Invalid arguments return status 2; success returns 0. Imports do not execute demos.

The model rejects non-integer timestamps, boolean/non-finite numeric fields, invalid OHLC bounds, and negative volume. Negative prices, flat candles, and zero volume are allowed. The loader adds header/order validation and CSV row numbers. Tests use unittest and can also run under pytest if installed. `.github/workflows/python-tests.yml` remains empty; CI is not active. The planned GUI stack remains PyQt6.

Other scaffold files remain placeholders. The AAPL/BTC datasets are on the prototype branch; M1 uses the shared synthetic fixture in `tests/fixtures/`.

## Desktop App & Benchmarks (M2–M5)

In an activated virtual environment, install PyQt6 and launch from the repository root:

```bash
python -m pip install -r requirements-gui.txt
python -m src.main --csv tests/fixtures/candles_m2_100.csv
```

Other useful launch & benchmark commands:

```bash
# Launch directly with 10,000 synthetic candles (activates dense OHLCV grouping)
python -m src.main --synthetic 10000

# Run the reproducible SegmentTree vs Linear Scan benchmark from CLI
python -m benchmarks.benchmark_queries

# Run all 60 unit + GUI tests
QT_QPA_PLATFORM=offscreen python -m unittest discover -s tests -v
```

Inside the desktop window (`Stock Chart — DSA Engine`), use the top toolbar to open CSVs, switch datasets, toggle **Replay Mode** (`Play`, `Step +1`, `Restart`, `Speed`), trigger **Live Update** (`O(log N)` same-timestamp replace) or **Stale Tick** (out-of-order rejection), and inspect all four members' algorithms live in the **DSA Inspector (4 Members)** side panel.

See the [4-member presentation guide](docs/presentation_guide.md) for each team member's live demo steps and algorithm explanation script.

## Team documentation

- [M2 setup and Dũng's first drawing task (English)](docs/m2_setup_and_dung_task.md)
- [M1 completion report and verification](docs/m1_completion.md)
- [Roadmap and responsibilities](ROADMAP.md)
- [Team plan revision report](docs/team_plan_report.md)
- [Research comparison](docs/research_comparison.md)
- [Module contracts](docs/interfaces.md)
- [Complexity and benchmarks](docs/complexity_analysis.md)
- [Git workflow](CONTRIBUTING.md)
