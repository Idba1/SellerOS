"""Validate PostgreSQL environment without including credential values in errors."""
import re
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured


def postgres_database(environment):
    database_url = environment.get("DATABASE_URL", "").strip()
    if database_url:
        return _database_from_url(database_url, environment)

    keys = ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_TEST_NAME")
    missing = [key for key in keys if not environment.get(key, "").strip()
               or environment[key].strip() == "REPLACE_ME"]
    if missing:
        raise ImproperlyConfigured("Required PostgreSQL configuration: " + ", ".join(missing))
    try:
        port = int(environment["DB_PORT"])
        timeout = int(environment.get("DB_CONNECT_TIMEOUT", "5"))
    except ValueError:
        raise ImproperlyConfigured("DB_PORT and DB_CONNECT_TIMEOUT must be integers.") from None
    if not 1 <= port <= 65535 or not 1 <= timeout <= 30:
        raise ImproperlyConfigured("DB_PORT must be 1–65535; DB_CONNECT_TIMEOUT must be 1–30 seconds.")
    name, test_name = environment["DB_NAME"].strip(), environment["DB_TEST_NAME"].strip()
    if not re.fullmatch(r"test_[A-Za-z0-9_]+", test_name) or test_name == name or len(test_name) > 63:
        raise ImproperlyConfigured("DB_TEST_NAME must be a distinct test_ name of at most 63 ASCII characters.")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": name, "USER": environment["DB_USER"].strip(),
        "PASSWORD": environment["DB_PASSWORD"],
        "HOST": environment["DB_HOST"].strip(), "PORT": str(port),
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"connect_timeout": timeout, "options": "-c statement_timeout=5000"},
        "TEST": {"NAME": test_name},
    }


def _database_from_url(database_url, environment):
    """Build Django's PostgreSQL config from a provider connection URL.

    Providers such as Render expose a single DATABASE_URL. Local development
    continues to use the validated DB_* variables above, while hosted services
    may omit test-database settings entirely.
    """
    parsed = urlparse(database_url)
    if parsed.scheme not in {"postgres", "postgresql"} or not parsed.hostname or not parsed.path.strip("/"):
        raise ImproperlyConfigured("DATABASE_URL must be a PostgreSQL URL with a host and database name.")
    try:
        port = parsed.port or 5432
    except ValueError:
        raise ImproperlyConfigured("DATABASE_URL must contain a valid port.") from None
    if not 1 <= port <= 65535:
        raise ImproperlyConfigured("DATABASE_URL port must be 1–65535.")
    query = parse_qs(parsed.query)
    sslmode = (query.get("sslmode") or [""])[0].strip()
    options = {"connect_timeout": int(environment.get("DB_CONNECT_TIMEOUT", "5"))}
    if sslmode:
        options["sslmode"] = sslmode
    options["options"] = "-c statement_timeout=5000"
    config = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname,
        "PORT": str(port),
        "CONN_MAX_AGE": 0,
        "OPTIONS": options,
    }
    test_name = environment.get("DB_TEST_NAME", "").strip()
    if test_name:
        config["TEST"] = {"NAME": test_name}
    return config
