# tx-receipt-parser

`receipt` reads a JSON export of transaction receipts and prints one line per
transaction with its status, gas used and log count, followed by a summary row.

## Quick start

```
$ python cli.py fixtures/receipts.json
0xaaa111...        block        16  success   gas     21000  logs  2
0xbbb222...        block        17  reverted  gas     21000  logs  0
total 2  failed 1  gas 42000  logs 2
```

Show only reverted transactions and their gas:

```
$ python cli.py fixtures/receipts.json --failed-only
0xbbb222...        block        17  reverted  gas     21000  logs  0
total 1  failed 1  gas 21000  logs 0
```

The same summary is available as JSON for downstream tooling:

```
$ python cli.py fixtures/receipts.json --json
{
  "total": 2,
  "succeeded": 1,
  "failed": 1,
  "gasUsed": 42000,
  "logs": 2,
  "receipts": [...]
}
```

## How it works

Each receipt is normalised before it is counted:

- `gasUsed`, `blockNumber` and similar quantities accept ints, decimal strings
  and `0x` hex strings.
- `status` accepts booleans, `0`/`1`, `0x0`/`0x1` and the words `success`,
  `failed` or `reverted`.
- `logs` must be a list; its length becomes the log count for that receipt.

The loader accepts a bare array, an object with a `receipts` key, or a single
receipt object, which covers most JSON-RPC dumps without pre-processing.

## Options

| Flag | Meaning |
| --- | --- |
| `receipts` | Path to the JSON file (required, positional) |
| `--failed-only` | Keep only reverted transactions in rows and totals |
| `--json` | Print the summary and rows as JSON instead of a table |

Exit codes: `0` on success, `2` when the file is missing, unreadable or not
valid receipt JSON. Errors are printed to stderr.

## Output format

Table rows are fixed width: transaction hash prefix, block number, status,
gas used and log count. The final row aggregates the rows that were printed,
so `--failed-only` also narrows the totals.

## Project layout

```
cli.py            argument parsing, rendering, exit codes
receipt.py        quantity/status parsing, Receipt model, summaries
tests/            unittest suites for the parser and the CLI
pyproject.toml    package metadata
```

## Development and tests

```
python -m unittest discover -s tests -v
python -m py_compile cli.py receipt.py
```

Both suites build their fixtures in temporary directories, so no sample data
is checked in.

## Limitations and license

Only receipts already exported to JSON are read; there is no RPC client and no
network access. Log payloads are counted, not decoded. Released under the MIT
license, see `LICENSE`.
