"""Parse Ethereum-style transaction receipts from JSON exports.

The module is dependency free: it accepts receipts as they are returned by
JSON-RPC clients, normalises the hex encoded quantities and exposes a small
summary model that the CLI renders.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


class ReceiptError(ValueError):
    """Raised when a receipt document cannot be interpreted."""


_HEX_PREFIXES = ("0x", "0X")
_TRUE_STATUS = {"0x1", "1", "true", "success"}
_FALSE_STATUS = {"0x0", "0", "false", "reverted", "failed"}


def parse_quantity(value: Any, field: str = "value") -> int:
    """Convert a JSON-RPC quantity into an integer.

    Accepts ints, decimal strings and ``0x`` prefixed hex strings. ``None`` is
treated as zero so partially populated receipts still parse.
    """
    if value is None:
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        if value < 0:
            raise ReceiptError(f"{field} must not be negative")
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return 0
        try:
            if text.startswith(_HEX_PREFIXES):
                return int(text, 16)
            return int(text, 10)
        except ValueError as exc:
            raise ReceiptError(f"{field} is not a number: {value!r}") from exc
    raise ReceiptError(f"{field} has unsupported type {type(value).__name__}")


def parse_status(value: Any) -> bool:
    """Return True for successful receipts and False for reverted ones."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value == 1
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _TRUE_STATUS:
            return True
        if text in _FALSE_STATUS:
            return False
    raise ReceiptError(f"unrecognised status value: {value!r}")


@dataclass(frozen=True)
class Receipt:
    """Normalised view of a single transaction receipt."""

    tx_hash: str
    block_number: int
    succeeded: bool
    gas_used: int
    log_count: int
    to_address: str

    @property
    def status_label(self) -> str:
        return "success" if self.succeeded else "reverted"

    @classmethod
    def from_dict(cls, payload: dict, index: int) -> "Receipt":
        if not isinstance(payload, dict):
            raise ReceiptError(f"receipt #{index} is not an object")
        tx_hash = payload.get("transactionHash") or payload.get("hash") or ""
        if not tx_hash:
            raise ReceiptError(f"receipt #{index} is missing transactionHash")
        logs = payload.get("logs") or []
        if not isinstance(logs, list):
            raise ReceiptError(f"receipt #{index} has non-list logs")
        return cls(
            tx_hash=str(tx_hash),
            block_number=parse_quantity(payload.get("blockNumber"), "blockNumber"),
            succeeded=parse_status(payload.get("status", 1)),
            gas_used=parse_quantity(payload.get("gasUsed"), "gasUsed"),
            log_count=len(logs),
            to_address=str(payload.get("to") or ""),
        )


def load_receipts(path: Path) -> list[Receipt]:
    """Read a receipt export from ``path`` and normalise every entry."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReceiptError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"{path} is not valid JSON: {exc.msg}") from exc
    if isinstance(document, dict):
        entries = document.get("receipts")
        if entries is None and "transactionHash" in document:
            entries = [document]
    else:
        entries = document
    if not isinstance(entries, list):
        raise ReceiptError("expected a list of receipts or an object with a receipts key")
    return [Receipt.from_dict(item, i) for i, item in enumerate(entries)]


@dataclass(frozen=True)
class Summary:
    """Aggregated counters over a set of receipts."""

    total: int
    succeeded: int
    failed: int
    gas_used: int
    logs: int

    @property
    def failure_rate(self) -> float:
        return 0.0 if self.total == 0 else self.failed / self.total


def summarize(receipts: Iterable[Receipt]) -> Summary:
    items = list(receipts)
    failed = sum(1 for item in items if not item.succeeded)
    return Summary(
        total=len(items),
        succeeded=len(items) - failed,
        failed=failed,
        gas_used=sum(item.gas_used for item in items),
        logs=sum(item.log_count for item in items),
    )


def filter_receipts(receipts: Iterable[Receipt], failed_only: bool) -> list[Receipt]:
    items = list(receipts)
    if not failed_only:
        return items
    return [item for item in items if not item.succeeded]


def format_row(receipt: Receipt) -> str:
    return (
        f"{receipt.tx_hash[:18]:<18}  block {receipt.block_number:>9}  "
        f"{receipt.status_label:<8}  gas {receipt.gas_used:>9}  logs {receipt.log_count:>2}"
    )
