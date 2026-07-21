"""Command line entry point for the transaction receipt parser."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from receipt import (
    ReceiptError,
    filter_receipts,
    format_row,
    load_receipts,
    summarize,
)

EXIT_OK = 0
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Parse transaction receipts and print gas used and log counts.",
    )
    parser.add_argument("receipts", type=Path, help="JSON file with one or more receipts")
    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="show only reverted transactions",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="emit the summary and rows as JSON",
    )
    return parser


def render(rows, summary, as_json: bool) -> str:
    if as_json:
        payload = {
            "total": summary.total,
            "succeeded": summary.succeeded,
            "failed": summary.failed,
            "gasUsed": summary.gas_used,
            "logs": summary.logs,
            "receipts": [
                {
                    "hash": item.tx_hash,
                    "blockNumber": item.block_number,
                    "status": item.status_label,
                    "gasUsed": item.gas_used,
                    "logs": item.log_count,
                }
                for item in rows
            ],
        }
        return json.dumps(payload, indent=2)
    lines = [format_row(item) for item in rows]
    lines.append(
        f"total {summary.total}  failed {summary.failed}  "
        f"gas {summary.gas_used}  logs {summary.logs}"
    )
    return "\n".join(lines)


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        receipts = load_receipts(args.receipts)
    except ReceiptError as exc:
        print(f"receipt: {exc}", file=sys.stderr)
        return EXIT_ERROR
    rows = filter_receipts(receipts, args.failed_only)
    summary = summarize(rows)
    print(render(rows, summary, args.as_json))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
