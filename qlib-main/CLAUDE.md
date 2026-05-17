# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Development Commands

```bash
# Install core (compiles Cython extensions in qlib/data/_libs/ first)
make install

# Full dev environment (all optional deps)
make dev

# Run linting
make black      # black . -l 120 --check --diff
make pylint     # pylint qlib/ and scripts/
make flake8     # flake8 qlib/
make mypy       # mypy qlib/

# Build docs
make docs-gen   # sphinx-build docs/ public/

# Build wheel
make build
```

**Windows notes**: `make` targets work but some assume `/bin/bash`; run individual pip/python commands directly if needed.

## Architecture Overview

Qlib is Microsoft's AI-oriented quantitative investment platform. It covers the full ML pipeline: data preparation → model training → backtesting → analysis.

### Layer Model

1. **Data Layer** (`qlib/data/`) — Providers abstract over storage backends. The global `D` (an `ExpressionProvider` instance) is the main data access API. Key abstractions: `CalendarProvider`, `InstrumentProvider`, `FeatureProvider`, `ExpressionProvider`, `DatasetProvider`. Cython extensions in `_libs/` (rolling, expanding) must be compiled before first use.

2. **Model Layer** (`qlib/model/`) — `BaseModel` → `Model` (with `fit`/`predict`). The `trainer.py` module handles the training loop via `task_train`. Config-driven: models are instantiated by `init_instance_by_config()` from YAML.

3. **Workflow Layer** (`qlib/workflow/`) — MLflow-based experiment tracking. The global `R` is the main recorder API (`R.start()`, `R.log_params()`, `R.save_objects()`, etc.). Pre-built record templates in `record_temp.py` (SignalRecord, PortAnaRecord, SigAnaRecord).

4. **Backtest Layer** (`qlib/backtest/`) — Simulated exchange with nested decision/execution support. Components: `exchange.py`, `executor.py`, `account.py`, `position.py`, `decision.py`, `signal.py`.

5. **Strategy Layer** (`qlib/strategy/`) — Base strategy class; concrete implementations in `qlib/contrib/strategy/` (e.g., `TopkDropoutStrategy`).

6. **Contrib** (`qlib/contrib/`) — User-contributed implementations: data handlers (Alpha158, Alpha360), models (LGBModel, XGBModel, etc.), strategies, rolling, meta-learning, online serving.

7. **RL** (`qlib/rl/`) — Reinforcement learning framework for order execution and portfolio management, built on tianshou and gym.

### Key Globals

- `C` (`qlib.config.Config`) — Central config singleton, initialized via `qlib.init()`
- `D` (`qlib.data.data.ExpressionProvider`) — Data access facade
- `R` (`qlib.workflow.QlibRecorder`) — Experiment/recorder manager

### Two Usage Modes

1. **Config-driven** (`qrun`): `qrun workflow_config.yaml` runs the full pipeline from a YAML file. The config specifies `qlib_init`, `task` (model + dataset + records), and analysis.
2. **Programmatic** (`workflow_by_code.py`): Build the pipeline in Python using `init_instance_by_config()`.

### Data Flow

```
YAML config → qrun → init_instance_by_config() for each component
                    → Model.fit(dataset) → Model.predict(dataset)
                    → SignalRecord → SigAnaRecord → PortAnaRecord
                    → Backtest results + graphical reports
```

### Pipeline Records

The typical workflow records (defined in `qlib/workflow/record_temp.py`):
- `SignalRecord` — Generates model prediction signals
- `SigAnaRecord` — Signal analysis (IC, IR, etc.)
- `PortAnaRecord` — Portfolio analysis through backtesting

### Tests

Tests live in two places:
- `tests/` — Standalone test modules (backtest, model, data, Ops, RL, etc.)
- `qlib/tests/` — Test utilities and configs used by examples and CI

Use pytest directly for individual tests:
```bash
pytest tests/model/test_xxx.py
pytest tests/backtest/test_xxx.py
```
