import json
import tempfile
import unittest
from pathlib import Path

from receipt import (
    Receipt,
    ReceiptError,
    filter_receipts,
    format_row,
    load_receipts,
    parse_quantity,
    parse_status,
    summarize,
)


SAMPLE = [
    {
        "transactionHash": "0xaaa111",
        "blockNumber": "0x10",
        "status": "0x1",
        "gasUsed": "0x5208",
        "to": "0xdead",
        "logs": [{"index": 0}, {"index": 1}],
    },
    {
        "transactionHash": "0xbbb222",
        "blockNumber": 17,
        "status": "0x0",
        "gasUsed": 21000,
        "logs": [],
    },
]


def write_document(payload) -> Path:
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    )
    with handle:
        json.dump(payload, handle)
    return Path(handle.name)


class QuantityTest(unittest.TestCase):
    def test_hex_and_decimal_agree(self):
        self.assertEqual(parse_quantity("0x5208"), 21000)
        self.assertEqual(parse_quantity("21000"), 21000)
        self.assertEqual(parse_quantity(None), 0)

    def test_negative_int_rejected(self):
        with self.assertRaises(ReceiptError):
            parse_quantity(-1, "gasUsed")

    def test_garbage_rejected(self):
        with self.assertRaises(ReceiptError):
            parse_quantity("twenty-one", "gasUsed")


class StatusTest(unittest.TestCase):
    def test_success_spellings(self):
        for value in (True, 1, "0x1", "1", "success"):
            self.assertTrue(parse_status(value))

    def test_failure_spellings(self):
        for value in (False, 0, "0x0", "reverted", "failed"):
            self.assertFalse(parse_status(value))

    def test_unknown_status_rejected(self):
        with self.assertRaises(ReceiptError):
            parse_status("pending")


class ReceiptModelTest(unittest.TestCase):
    def test_counts_logs_and_gas(self):
        receipt = Receipt.from_dict(SAMPLE[0], 0)
        self.assertTrue(receipt.succeeded)
        self.assertEqual(receipt.gas_used, 21000)
        self.assertEqual(receipt.log_count, 2)
        self.assertEqual(receipt.block_number, 16)

    def test_missing_hash_rejected(self):
        with self.assertRaises(ReceiptError):
            Receipt.from_dict({"gasUsed": 1}, 3)


class LoadTest(unittest.TestCase):
    def test_bare_list(self):
        path = write_document(SAMPLE)
        self.assertEqual(len(load_receipts(path)), 2)

    def test_wrapped_object(self):
        path = write_document({"receipts": SAMPLE})
        self.assertEqual(len(load_receipts(path)), 2)

    def test_single_receipt_object(self):
        path = write_document(SAMPLE[0])
        self.assertEqual(len(load_receipts(path)), 1)

    def test_broken_json(self):
        path = write_document("{not json")
        with self.assertRaises(ReceiptError):
            load_receipts(path)


class SummaryTest(unittest.TestCase):
    def setUp(self):
        self.receipts = [Receipt.from_dict(item, i) for i, item in enumerate(SAMPLE)]

    def test_totals(self):
        summary = summarize(self.receipts)
        self.assertEqual(summary.total, 2)
        self.assertEqual(summary.failed, 1)
        self.assertEqual(summary.gas_used, 42000)
        self.assertEqual(summary.logs, 2)
        self.assertAlmostEqual(summary.failure_rate, 0.5)

    def test_failed_only_filter(self):
        rows = filter_receipts(self.receipts, True)
        self.assertEqual([row.tx_hash for row in rows], ["0xbbb222"])

    def test_format_row_mentions_status(self):
        self.assertIn("reverted", format_row(self.receipts[1]))
