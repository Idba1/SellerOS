# SellerOS ML research environment

SML-04 establishes a reproducible **offline research** environment. It is separate from the Django runtime environment and is not a deployment, inference, or model-release environment.

## Approved dependency boundary

Direct research packages are pinned in `backend/requirements-ml.in` and their resolver output is pinned in `backend/requirements-ml.txt`:

| Package | Resolved version | Role |
| --- | ---: | --- |
| NumPy | 2.5.5 | Numeric arrays and deterministic random generators |
| pandas | 3.1.1 | Tabular research adapters and quality reports |
| scikit-learn | 1.9.1 | Time-aware split utilities and future classical ML experiments |
| joblib | 1.6.0 | Future trusted local artifact utility; no artifact is created in SML-04 |

The lock also records resolver-required transitive packages: cloudpickle 3.1.3, narwhals 2.29.0, python-dateutil 4.0.0, SciPy 1.18.1, threadpoolctl 3.8.0, and tzdata 2026.6. These versions were installed successfully on Windows x64 using Python 3.12.14. Django, DRF, PostgreSQL drivers, and frontend packages remain only in their existing environments.

`openpyxl` is intentionally absent: UCI Online Retail II remains unapproved and its workbook adapter belongs to a later approved data task. XGBoost, Prophet, deep-learning frameworks, MLflow, notebooks, plotting libraries, datasets, and provider SDKs are not approved by SML-04.

## Windows setup and verification

From repository root, create the separate environment once:

```powershell
& backend/.venv/Scripts/python.exe -m venv backend/.venv-ml
& backend/.venv-ml/Scripts/python.exe -m pip install --disable-pip-version-check -r backend/requirements-ml.txt
& backend/.venv-ml/Scripts/python.exe -m pip check
Push-Location backend
try {
    & ./.venv-ml/Scripts/python.exe -m unittest ml_research.tests.test_environment_smoke -v
} finally {
    Pop-Location
}
```

`backend/.venv-ml/` is ignored by Git. Do not install ML packages into `backend/.venv`, and do not activate the research environment for Django commands.

## Determinism and resource profile

Use explicit seeds for every stochastic library and persist the seed in a local experiment record. The standard pattern is `random.seed(seed)`, `numpy.random.default_rng(seed)`, and the relevant scikit-learn estimator/splitter `random_state=seed`. Chronological train/validation/test splits remain mandatory for time-dependent work.

The SML-04 smoke test is offline and uses no business data. For local/CI research checks, run one process with one numerical worker:

```powershell
$env:OMP_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
```

The current environment has no scheduler, no cloud runtime, and no enforced process-memory controller. Until a later task adds a validated bounded-data adapter, research jobs must remain limited to the SML-02 default synthetic shape (at most 3 stores × 20 products × 365 daily points) or another explicitly documented, approved bounded subset. No model training, artifact persistence, or production inference is authorized by this environment.

## CI/offline mode

CI may install `backend/requirements-ml.txt`, run `pip check`, and execute the smoke test above without network access after dependency installation. Dataset adapters must use temporary synthetic fixtures in CI; raw `data/raw/`, generated data, model artifacts, and credentials remain ignored. A benchmark package or a SellerOS database is never required for the SML-04 check.
