import hashlib
import json
from copy import deepcopy
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from apps.forecast.synthetic import (
    SyntheticDatasetConfig,
    generate_synthetic_historical_sales,
    write_synthetic_dataset,
)
from ml_research.benchmark_registry import registered_benchmark_datasets
from ml_research.dataset_adapters import (
    DatasetAdapterError,
    load_synthetic_historical_sales,
    require_approved_public_benchmark,
)


class SyntheticDatasetAdapterTests(TestCase):
    def dataset_path(
        self, temporary_directory: str, filename: str = "synthetic-history.json"
    ) -> Path:
        dataset = generate_synthetic_historical_sales(
            SyntheticDatasetConfig(
                start_date=date(2026, 1, 1),
                day_count=70,
                store_count=2,
                products_per_store=2,
                seed=23,
            )
        )
        target = Path(temporary_directory) / filename
        return write_synthetic_dataset(dataset=dataset, output_path=target)

    def test_adapter_preserves_missing_vs_zero_and_produces_quality_report(self):
        with TemporaryDirectory() as temporary_directory:
            normalized = load_synthetic_historical_sales(self.dataset_path(temporary_directory))

        report = normalized.report
        self.assertEqual(report.series_count, 4)
        self.assertEqual(report.complete_series_count, 3)
        self.assertEqual(report.incomplete_series_count, 1)
        self.assertGreater(report.observation_count, 0)
        self.assertIn(("complete_known_zero_sales", 1), report.issue_counts)
        self.assertIn(("history_coverage_unknown", 1), report.issue_counts)
        self.assertEqual(
            [row.period_date for row in normalized.observations],
            sorted(row.period_date for row in normalized.observations),
        )

    def test_malformed_duplicate_and_out_of_range_rows_are_rejected(self):
        with TemporaryDirectory() as temporary_directory:
            path = self.dataset_path(temporary_directory, "duplicate.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["series"][0]["observations"].append(
                deepcopy(payload["series"][0]["observations"][0])
            )
            self.refresh_fingerprint(payload)
            self.write_payload(path, payload)
            with self.assertRaises(DatasetAdapterError):
                load_synthetic_historical_sales(path)

            path = self.dataset_path(temporary_directory, "out-of-range.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["series"][0]["observations"][0]["period_date"] = "2028-01-01"
            self.refresh_fingerprint(payload)
            self.write_payload(path, payload)
            with self.assertRaises(DatasetAdapterError):
                load_synthetic_historical_sales(path)

    def test_altered_fingerprint_and_nonfinite_or_invalid_units_are_rejected(self):
        with TemporaryDirectory() as temporary_directory:
            path = self.dataset_path(temporary_directory, "tampered-fingerprint.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["fingerprint_sha256"] = "0" * 64
            self.write_payload(path, payload)
            with self.assertRaises(DatasetAdapterError):
                load_synthetic_historical_sales(path)

            path = self.dataset_path(temporary_directory, "nonfinite.json")
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["series"][0]["observations"][0]["delivered_units"] = float("nan")
            self.refresh_fingerprint(payload)
            self.write_payload(path, payload)
            with self.assertRaises(DatasetAdapterError):
                load_synthetic_historical_sales(path)

    def test_unapproved_public_benchmarks_remain_blocked(self):
        for specification in registered_benchmark_datasets():
            with self.assertRaises(DatasetAdapterError):
                require_approved_public_benchmark(specification)

    @staticmethod
    def write_payload(path: Path, payload: dict[str, object]) -> None:
        path.write_text(json.dumps(payload), encoding="utf-8")

    @staticmethod
    def refresh_fingerprint(payload: dict[str, object]) -> None:
        unsigned_payload = dict(payload)
        unsigned_payload.pop("fingerprint_sha256", None)
        payload["fingerprint_sha256"] = hashlib.sha256(
            json.dumps(
                unsigned_payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=True,
            ).encode("utf-8")
        ).hexdigest()
