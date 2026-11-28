"""Registry and local verification for manually acquired research benchmarks."""
from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path


SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
PENDING_OWNER_APPROVAL = "pending_owner_approval"
TERMS_REVIEW_BLOCKED = "terms_review_blocked"
APPROVED_RESEARCH = "approved_research"


class BenchmarkRegistryError(ValueError):
    """Safe error for invalid or unapproved research benchmark input."""


@dataclass(frozen=True)
class BenchmarkFileSpec:
    filename: str
    required_columns: tuple[str, ...]


@dataclass(frozen=True)
class BenchmarkDatasetSpec:
    dataset_id: str
    title: str
    version: str
    source_url: str
    citation: str
    licence_or_terms: str
    approval_status: str
    intended_research_uses: tuple[str, ...]
    restrictions: tuple[str, ...]
    expected_files: tuple[BenchmarkFileSpec, ...]


@dataclass(frozen=True)
class ManualAcquisitionReceipt:
    dataset_id: str
    version: str
    source_url: str
    file_sha256: dict[str, str]


def registered_benchmark_datasets() -> tuple[BenchmarkDatasetSpec, ...]:
    """Return registered source metadata only; this function never downloads data."""

    return (
        BenchmarkDatasetSpec(
            dataset_id="uci-online-retail-ii-502",
            title="UCI Online Retail II",
            version="UCI-502 DOI-10.24432/C5CG6D",
            source_url="https://archive.ics.uci.edu/dataset/502/online+retail+ii",
            citation=(
                "Chen, D. (2012). Online Retail II [Dataset]. "
                "UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D."
            ),
            licence_or_terms="CC BY 4.0; attribution and owner approval still required.",
            approval_status=PENDING_OWNER_APPROVAL,
            intended_research_uses=(
                "offline customer purchase and RFM research",
                "fixed-horizon revenue-proxy research",
                "basket research",
            ),
            restrictions=(
                "Do not import into SellerOS tenant tables.",
                "Do not claim UK retail findings represent SellerOS sellers.",
                "Do not infer delivery state, true cost, inventory, lead time, or tenant identity.",
                "Customer identifiers and transaction fields remain governed research data.",
            ),
            expected_files=(
                BenchmarkFileSpec(
                    filename="online_retail_II.xlsx",
                    required_columns=(
                        "InvoiceNo",
                        "StockCode",
                        "Description",
                        "Quantity",
                        "InvoiceDate",
                        "UnitPrice",
                        "CustomerID",
                        "Country",
                    ),
                ),
            ),
        ),
        BenchmarkDatasetSpec(
            dataset_id="kaggle-m5-forecasting-accuracy",
            title="M5 Forecasting - Accuracy",
            version="competition-data-package",
            source_url="https://www.kaggle.com/competitions/m5-forecasting-accuracy/data",
            citation=(
                "Makridakis, S., Spiliotis, E., and Assimakopoulos, V. (2020). "
                "M5 Forecasting - Accuracy. Kaggle competition data."
            ),
            licence_or_terms=(
                "Subject to Kaggle competition rules; terms acceptance and owner review are required."
            ),
            approval_status=TERMS_REVIEW_BLOCKED,
            intended_research_uses=(
                "offline product/store daily-demand forecasting research",
                "chronological baseline and candidate comparison",
            ),
            restrictions=(
                "Do not download, redistribute, or use before rules review and owner approval.",
                "Do not present Walmart/US results as Bangladesh social-commerce performance.",
                "Do not infer SellerOS delivery state, inventory, stockouts, or supplier lead time.",
            ),
            expected_files=(
                BenchmarkFileSpec(
                    filename="calendar.csv",
                    required_columns=("date", "wm_yr_wk", "d"),
                ),
                BenchmarkFileSpec(
                    filename="sell_prices.csv",
                    required_columns=("store_id", "item_id", "wm_yr_wk", "sell_price"),
                ),
                BenchmarkFileSpec(
                    filename="sales_train_validation.csv",
                    required_columns=("item_id", "store_id", "d_1"),
                ),
            ),
        ),
    )


def validate_registry(specifications: tuple[BenchmarkDatasetSpec, ...]) -> None:
    """Validate static registry metadata before any local package is considered."""

    identifiers: set[str] = set()
    for specification in specifications:
        if not specification.dataset_id or specification.dataset_id in identifiers:
            raise BenchmarkRegistryError("Dataset identifiers must be unique and non-empty.")
        identifiers.add(specification.dataset_id)
        if not specification.version or not specification.source_url.startswith("https://"):
            raise BenchmarkRegistryError("Each dataset needs a version and HTTPS source URL.")
        if specification.approval_status not in {
            PENDING_OWNER_APPROVAL,
            TERMS_REVIEW_BLOCKED,
            APPROVED_RESEARCH,
        }:
            raise BenchmarkRegistryError("Dataset approval status is invalid.")
        if not specification.citation or not specification.licence_or_terms:
            raise BenchmarkRegistryError("Dataset citation and licence/terms are required.")
        expected_names = [file_spec.filename for file_spec in specification.expected_files]
        if not expected_names or len(expected_names) != len(set(expected_names)):
            raise BenchmarkRegistryError("Expected dataset filenames must be unique and non-empty.")
        if any(not file_spec.required_columns for file_spec in specification.expected_files):
            raise BenchmarkRegistryError("Each expected file needs required schema columns.")


def verify_manual_acquisition(
    *,
    specification: BenchmarkDatasetSpec,
    receipt: ManualAcquisitionReceipt,
    directory: Path,
) -> None:
    """Verify a manually approved local package without network access or parsing PII.

    CSV headers receive a lightweight schema check. XLSX content validation is
    deliberately deferred to a later adapter task because no spreadsheet parser
    dependency is approved in SML-03.
    """

    validate_registry((specification,))
    if specification.approval_status != APPROVED_RESEARCH:
        raise BenchmarkRegistryError("Owner approval is required before local benchmark use.")
    if (
        receipt.dataset_id != specification.dataset_id
        or receipt.version != specification.version
        or receipt.source_url != specification.source_url
    ):
        raise BenchmarkRegistryError("Receipt metadata does not match the registered dataset.")
    expected_names = {file_spec.filename for file_spec in specification.expected_files}
    if set(receipt.file_sha256) != expected_names:
        raise BenchmarkRegistryError("Receipt must contain one checksum for every expected file.")
    root = Path(directory)
    if not root.is_dir():
        raise BenchmarkRegistryError("Manual dataset directory does not exist.")
    for file_spec in specification.expected_files:
        expected_checksum = receipt.file_sha256[file_spec.filename]
        if not SHA256_PATTERN.fullmatch(expected_checksum):
            raise BenchmarkRegistryError("Receipt checksums must be lowercase SHA-256 values.")
        path = root / file_spec.filename
        if not path.is_file():
            raise BenchmarkRegistryError("Expected benchmark file is missing.")
        if _sha256_file(path) != expected_checksum:
            raise BenchmarkRegistryError("Benchmark file checksum does not match its receipt.")
        if path.suffix.lower() == ".csv":
            _verify_csv_header(path, file_spec.required_columns)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_csv_header(path: Path, required_columns: tuple[str, ...]) -> None:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle), None)
    if header is None or not set(required_columns).issubset(header):
        raise BenchmarkRegistryError("Benchmark CSV does not match the registered schema.")
