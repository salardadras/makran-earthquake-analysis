#!/usr/bin/env python3
"""Run provisional modular summaries in a new output directory."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from makran.data.pipeline import load_config, run
from makran.logging import configure_logging, get_logger


def main() -> int:
    """Run the selected provisional research stage from the command line."""
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("week1", "week2", "week3", "all"), required=True)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    args = parser.parse_args()
    try:
        config_path = args.config.resolve()
        output = run(load_config(config_path), config_path.parent, args.stage)
    except (OSError, ValueError, UnicodeError) as error:
        get_logger("cli").error("Pipeline stopped: %s", error)
        return 1
    print(f"Provisional summaries written to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
