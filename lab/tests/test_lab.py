import json
from pathlib import Path
import unittest

from lab.profiling.trace import validate


class TraceTest(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).parents[1] / "profiling/synthetic.jsonl"
        self.rows = [json.loads(line) for line in fixture.read_text().splitlines()]

    def validate_rows(self):
        return validate(map(json.dumps, self.rows))

    def test_synthetic_fixture(self):
        self.assertEqual(self.validate_rows(), 5)

    def test_counters_and_byte_type(self):
        self.rows[1]["hits"] = 2
        with self.assertRaisesRegex(ValueError, "line 2: inconsistent"):
            self.validate_rows()
        self.rows[1]["hits"] = 1
        self.rows[2]["bytes"] = True
        with self.assertRaisesRegex(ValueError, "line 3: invalid copy"):
            self.validate_rows()

    def test_clock_and_interval(self):
        self.rows[2]["clock"] = "host"
        with self.assertRaisesRegex(ValueError, "device interval"):
            self.validate_rows()
        self.rows[2]["clock"] = "gpu:0"
        self.rows[2]["end_ns"] = 0
        with self.assertRaisesRegex(ValueError, "invalid timing interval"):
            self.validate_rows()

    def test_duplicate_id(self):
        self.rows.append(self.rows[-1])
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            self.validate_rows()

    def test_required_header(self):
        with self.assertRaisesRegex(ValueError, "missing run header"):
            validate([])
        del self.rows[0]
        with self.assertRaisesRegex(ValueError, "version 1 run header"):
            self.validate_rows()
