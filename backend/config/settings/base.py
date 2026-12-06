"""Shared Django settings with validated PostgreSQL configuration."""
import json
import os
from uuid import UUID
from pathlib import Path
from urllib.parse import urlparse
from datetime import date

from django.core.exceptions import ImproperlyConfigured
from apps.ai.providers.configuration import load_llm_provider_policy
from core.database import postgres_database

BASE_DIR = Path(__file__).resolve().parents[2]
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY.strip():
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be supplied in the environment.")
if SECRET_KEY.strip() == "REPLACE_ME":
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must not use the example placeholder.")

# Provider policy contains no API key. PLAN-06 currently permits no provider
# execution or spend; any non-disabled LLM environment configuration fails closed.
LLM_PROVIDER_POLICY = load_llm_provider_policy(os.environ)

_forecast_ml_inference_flag = os.environ.get("FORECAST_ML_INFERENCE_ENABLED", "false").strip().lower()
if _forecast_ml_inference_flag not in {"true", "false"}:
    raise ImproperlyConfigured("FORECAST_ML_INFERENCE_ENABLED must be true or false.")
# SML-11 keeps this disabled by default. No view loads an artifact in this task.
FORECAST_ML_INFERENCE_ENABLED = _forecast_ml_inference_flag == "true"
FORECAST_ML_ARTIFACT_ROOT = BASE_DIR / "var" / "ml-artifacts"
_forecast_baseline_api_flag = os.environ.get("FORECAST_BASELINE_API_ENABLED", "false").strip().lower()
if _forecast_baseline_api_flag not in {"true", "false"}:
    raise ImproperlyConfigured("FORECAST_BASELINE_API_ENABLED must be true or false.")
FORECAST_BASELINE_API_ENABLED = _forecast_baseline_api_flag == "true"

# The only complete-history exception is a server-configured, synthetic demo
# manifest.  Editable owner/store labels are not provenance.  The store UUID is
# intentionally supplied by protected environment configuration (there is no
# personal-email default), while the seeded product identities are fixed in
# source to the reviewed 80-product manifest.
TRUSTED_SYNTHETIC_DEMO_STORE_ID = os.environ.get(
    "SELLEROS_SYNTHETIC_DEMO_STORE_ID", ""
).strip().lower()
TRUSTED_SYNTHETIC_DEMO_OWNER_EMAIL = os.environ.get(
    "SELLEROS_SYNTHETIC_DEMO_OWNER_EMAIL", ""
).strip().lower()
TRUSTED_SYNTHETIC_DEMO_STORE_NAME = "Rupkotha"
TRUSTED_SYNTHETIC_DEMO_PRODUCT_PREFIX = "RUP-SYN-P-"
TRUSTED_SYNTHETIC_DEMO_PRODUCT_SKUS = frozenset(
    f"{TRUSTED_SYNTHETIC_DEMO_PRODUCT_PREFIX}{index:03d}" for index in range(1, 81)
)


def _trusted_product_ids(raw: str) -> dict[str, str]:
    """Parse the protected SKU-to-UUID manifest; malformed entries fail closed."""
    try:
        payload = json.loads(raw or "{}")
    except (TypeError, ValueError):
        return {}
    if not isinstance(payload, dict):
        return {}
    manifest: dict[str, str] = {}
    for sku, value in payload.items():
        try:
            manifest[str(sku).strip().upper()] = str(UUID(str(value)))
        except (TypeError, ValueError):
            continue
    return manifest


TRUSTED_SYNTHETIC_DEMO_PRODUCT_IDS = _trusted_product_ids(
    os.environ.get("SELLEROS_SYNTHETIC_DEMO_PRODUCT_IDS", "")
)
TRUSTED_SYNTHETIC_SEED_PRODUCT_COUNT = 80
TRUSTED_SYNTHETIC_SEED_ORDER_COUNT = 2300
# The local Rupkotha demo includes the reviewed 600-day seed plus the
# authorized recent-history extension through 2026-12-05 (704 calendar days).
TRUSTED_SYNTHETIC_SEED_HISTORY_DAYS = 704
TRUSTED_SYNTHETIC_SEED_DELIVERY_OFFSET_DAYS = 4
try:
    TRUSTED_SYNTHETIC_HISTORY_START = date.fromisoformat(
        os.environ.get("SELLEROS_SYNTHETIC_HISTORY_START", "2025-01-01")
    )
    TRUSTED_SYNTHETIC_HISTORY_END = date.fromisoformat(
        os.environ.get("SELLEROS_SYNTHETIC_HISTORY_END", "2026-12-05")
    )
except ValueError as error:
    raise ImproperlyConfigured("Synthetic history dates must use YYYY-MM-DD.") from error
if TRUSTED_SYNTHETIC_HISTORY_END < TRUSTED_SYNTHETIC_HISTORY_START:
    raise ImproperlyConfigured("Synthetic history end must not precede its start.")

# Live customer scores stay disabled pending independent qualification. The
# separate synthetic demo never reads SellerOS customer records.
_customer_prediction_live_flag = os.environ.get("CUSTOMER_PREDICTION_ENABLED", "false").strip().lower()
_customer_prediction_demo_flag = os.environ.get("CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED", "true").strip().lower()
if _customer_prediction_live_flag not in {"true", "false"} or _customer_prediction_demo_flag not in {"true", "false"}:
    raise ImproperlyConfigured("Customer prediction flags must be true or false.")
CUSTOMER_PREDICTION_ENABLED = _customer_prediction_live_flag == "true"
CUSTOMER_PREDICTION_RESEARCH_DEMO_ENABLED = _customer_prediction_demo_flag == "true"

INSTALLED_APPS = [
    "core.apps.CoreConfig",
    "apps.accounts.apps.AccountsConfig",
    "apps.catalog.apps.CatalogConfig",
    "apps.customers.apps.CustomersConfig",
    "apps.inventory.apps.InventoryConfig",
    "apps.orders.apps.OrdersConfig",
    "apps.expenses.apps.ExpensesConfig",
    "apps.analytics.apps.AnalyticsConfig",
    "apps.segmentation.apps.SegmentationConfig",
    "apps.forecast.apps.ForecastConfig",
    "apps.assistant.apps.AssistantConfig",
    "apps.advisor.apps.AdvisorConfig",
    "apps.notifications.apps.NotificationsConfig",
    "rest_framework",
    "rest_framework.authtoken",
]
AUTH_USER_MODEL = "accounts.Account"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "core.api.exceptions.exception_handler",
    "DEFAULT_PAGINATION_CLASS": "core.api.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_RATES": {
        "auth_register": "3/hour",
        "auth_login": "5/min",
        "auth_password_reset": "3/hour",
        "assistant_draft": "10/hour",
        "customer_prediction_research_demo": "10/hour",
    },
}
PASSWORD_RESET_FRONTEND_URL = os.environ.get(
    "PASSWORD_RESET_FRONTEND_URL", "http://127.0.0.1:5173/reset-password"
).strip()
_password_reset_url = urlparse(PASSWORD_RESET_FRONTEND_URL)
if (
    _password_reset_url.scheme not in {"http", "https"}
    or not _password_reset_url.netloc
    or _password_reset_url.username
    or _password_reset_url.password
    or _password_reset_url.query
    or _password_reset_url.fragment
    or _password_reset_url.path.rstrip("/") != "/reset-password"
):
    raise ImproperlyConfigured(
        "PASSWORD_RESET_FRONTEND_URL must be an HTTP(S) /reset-password URL without credentials, query, or fragment."
    )
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "no-reply@selleros.invalid").strip()
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost").strip()
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "false").strip().lower() == "true"
# Context construction performs only local, store-scoped retrieval. Exceeding
# this bound discards the result and records a safe unavailable outcome.
ASSISTANT_CONTEXT_BUILD_MAX_SECONDS = 2.0
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {"default": postgres_database(os.environ)}
USE_TZ = True
# Technical Django default, not the business date-grouping policy (PLAN-03 DR-07).
TIME_ZONE = "UTC"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# URLs do not serve media; uploads/static collection are not implemented yet.
