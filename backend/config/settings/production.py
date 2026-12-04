"""Secure hosted configuration for the public synthetic demo deployment."""
import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403,E402

DEBUG = False

_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
_extra_hosts = [host.strip() for host in os.environ.get("SELLEROS_ALLOWED_HOSTS", "").split(",") if host.strip()]
ALLOWED_HOSTS = list(dict.fromkeys([host for host in [_render_host, *_extra_hosts] if host]))
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("RENDER_EXTERNAL_HOSTNAME or SELLEROS_ALLOWED_HOSTS must be configured.")

_cors_origins = [origin.strip().rstrip("/") for origin in os.environ.get("SELLEROS_CORS_ALLOWED_ORIGINS", "").split(",") if origin.strip()]
if not _cors_origins:
    raise ImproperlyConfigured("SELLEROS_CORS_ALLOWED_ORIGINS must contain the deployed frontend origin.")

INSTALLED_APPS += ["corsheaders"]
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    *MIDDLEWARE,
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
CORS_ALLOWED_ORIGINS = _cors_origins
CSRF_TRUSTED_ORIGINS = _cors_origins
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "true").strip().lower() == "true"
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
