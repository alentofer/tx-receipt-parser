import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from cli import main


SAMPLE = [
    {
        "transactionHash": "0xaaa",
        "blockNumber": "0x2",
        "status": "0x1",
        "gasUsed": "0x5208",
        "logs": [],
    },
    {
        "transactionHash": "0xbbb",
        "blockNumber": "0x3",
        "status": "0x0",
        "gasUsed": "0x100",
        "logs": [{}],
    },
]


def write_receipts(payload) -> Path:
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    )
    with handle:
        json.dump(payload, handle)
    return Path(handle.name)


class CliTest(unittest.TestCase):
    def run_cli(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = main(argv)
        return code, buffer.getvalue()

    def test_full_report(self):
        code, output = self.run_cli([str(write_receipts(SAMPLE))])
        self.assertEqual(code, 0)
        self.assertIn("0xaaa", output)
        self.assertIn("total 2", output)

    def test_failed_only_hides_success(self):
        code, output = self.run_cli([str(write_receipts(SAMPLE)), "--failed-only"])
        self.assertEqual(code, 0)
        self.assertNotIn("0xaaa", output)
        self.assertIn("0xbbb", output)
        self.assertIn("total 1", output)

    def test_json_output(self):
        code, output = self.run_cli([str(write_receipts(SAMPLE)), "--json"])
        payload = json.loads(output)
        self.assertEqual(code, 0)
        self.assertEqual(payload["failed"], 1)
        self.assertEqual(payload["gasUsed"], 21000 + 256)
        self.assertEqual(len(payload["receipts"]), 2)

    def test_missing_file_returns_error(self):
        code, _ = self.run_cli(["does-not-exist.json"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
