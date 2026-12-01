"""Command-line access to the engine, for hand-checking golden cases.

Example (PowerShell)::

    uv run tariff-engine --tariffs ..\\..\\data\\tariffs --allow-draft `
        --start 2026-06-01 --end 2026-07-01 --units 145
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from decimal import Decimal, InvalidOperation

from .engine import TariffBook, calculate
from .errors import TariffEngineError
from .loader import load_directory
from .models import CalculationInput


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tariff-engine", description=__doc__)
    parser.add_argument("--tariffs", required=True, help="directory of tariff YAML files")
    parser.add_argument("--category", default="DOMESTIC")
    parser.add_argument("--start", required=True, help="period start, YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="period end (exclusive), YYYY-MM-DD")
    parser.add_argument("--units", required=True, help="units in kWh, e.g. 145 or 145.50")
    parser.add_argument("--allow-draft", action="store_true", help="also use draft versions")
    args = parser.parse_args(argv)

    versions, problems = load_directory(args.tariffs)
    for problem in problems:
        print(f"skipped {problem.path}: {problem.code} {problem.message}", file=sys.stderr)
    try:
        units = Decimal(args.units)
        calc_input = CalculationInput(
            category=args.category,
            period_start=date.fromisoformat(args.start),
            period_end=date.fromisoformat(args.end),
            units_kwh=units,
        )
        result = calculate(calc_input, TariffBook(versions), allow_draft=args.allow_draft)
    except (ValueError, InvalidOperation) as exc:
        print(f"error: invalid argument: {exc}", file=sys.stderr)
        return 2
    except TariffEngineError as exc:
        print(f"error: {exc.code}: {exc.message} {exc.details}", file=sys.stderr)
        return 1
    print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
