import hashlib
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

from ml_research.benchmark_registry import (
    APPROVED_RESEARCH,
    BenchmarkDatasetSpec,
    BenchmarkFileSpec,
    BenchmarkRegistryError,
    ManualAcquisitionReceipt,
    registered_benchmark_datasets,
    validate_registry,
    verify_manual_acquisition,
)


class BenchmarkRegistryTests(SimpleTestCase):
    def test_registered_sources_are_complete_and_not_approved_for_use(self):
        specifications = registered_benchmark_datasets()

        validate_registry(specifications)

        self.assertEqual(
            {item.dataset_id for item in specifications},
            {"uci-online-retail-ii-502", "kaggle-m5-forecasting-accuracy"},
        )
        self.assertTrue(all(item.approval_status != APPROVED_RESEARCH for item in specifications))

    def test_registry_rejects_duplicate_identifiers(self):
        item = registered_benchmark_datasets()[0]
        with self.assertRaises(BenchmarkRegistryError):
            validate_registry((item, item))

    def test_manual_receipt_verifies_tiny_csv_schema_and_checksum(self):
        specification = BenchmarkDatasetSpec(
            dataset_id="approved-test-benchmark",
            title="Approved test benchmark",
            version="test-v1",
            source_url="https://example.test/benchmark",
            citation="Synthetic test citation",
            licence_or_terms="Synthetic test terms",
            approval_status=APPROVED_RESEARCH,
            intended_research_uses=("test only",),
            restrictions=("not production",),
            expected_files=(
                BenchmarkFileSpec("series.csv", ("store_id", "item_id", "units")),
            ),
        )
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "series.csv"
            payload = b"store_id,item_id,units\na,b,3\n"
            path.write_bytes(payload)
            receipt = ManualAcquisitionReceipt(
                dataset_id=specification.dataset_id,
                version=specification.version,
                source_url=specification.source_url,
                file_sha256={"series.csv": hashlib.sha256(payload).hexdigest()},
            )

            verify_manual_acquisition(
                specification=specification,
                receipt=receipt,
                directory=Path(temporary_directory),
            )

    def test_missing_altered_or_unapproved_packages_are_rejected(self):
        specification = BenchmarkDatasetSpec(
            dataset_id="approved-test-benchmark",
            title="Approved test benchmark",
            version="test-v1",
            source_url="https://example.test/benchmark",
            citation="Synthetic test citation",
            licence_or_terms="Synthetic test terms",
            approval_status=APPROVED_RESEARCH,
            intended_research_uses=("test only",),
            restrictions=("not production",),
            expected_files=(BenchmarkFileSpec("series.csv", ("store_id",)),),
        )
        receipt = ManualAcquisitionReceipt(
            dataset_id=specification.dataset_id,
            version=specification.version,
            source_url=specification.source_url,
            file_sha256={"series.csv": "a" * 64},
        )
        with TemporaryDirectory() as temporary_directory:
            with self.assertRaises(BenchmarkRegistryError):
                verify_manual_acquisition(
                    specification=specification,
                    receipt=receipt,
                    directory=Path(temporary_directory),
                )
            path = Path(temporary_directory) / "series.csv"
            path.write_text("store_id\nstore-a\n", encoding="utf-8")
            with self.assertRaises(BenchmarkRegistryError):
                verify_manual_acquisition(
                    specification=specification,
                    receipt=receipt,
                    directory=Path(temporary_directory),
                )
            with self.assertRaises(BenchmarkRegistryError):
                verify_manual_acquisition(
                    specification=replace(specification, approval_status="pending_owner_approval"),
                    receipt=receipt,
                    directory=Path(temporary_directory),
                )
