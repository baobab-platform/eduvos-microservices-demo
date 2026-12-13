"""Check the dependency contract edge cases without a network service."""
import io
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services"))
import orders


class DependencyContractTest(unittest.TestCase):
    def test_wrong_json_shape_uses_bounded_retries_and_counts_failure(self):
        request = SimpleNamespace(trace_id="1"*32, traceparent="00-" + "1"*32 + "-" + "2"*16 + "-00")
        with (
            patch.multiple(orders, failures=0, opened_until=0, last_failure=None, resilience={}),
            patch.object(orders.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(b"[]")) as open_url,
            patch.object(orders.time, "sleep"),
        ):
            self.assertIsNone(orders.reserve("test-key", "COFFEE", 2, request))
            self.assertEqual(open_url.call_count, orders.RETRIES + 1)
            self.assertEqual(orders.resilience["failures"], 1)
            self.assertEqual(orders.resilience["last_failure"], "invalid_response")
