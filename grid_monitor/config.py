import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("GRID_DATA_DIR", BASE_DIR / "data"))
POSTGRES_DRIVER = os.environ.get("POSTGRES_DRIVER", "psycopg").strip().lower()
if POSTGRES_DRIVER != "psycopg":
    POSTGRES_DRIVER = "psycopg"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _running_on_render() -> bool:
    return _env_bool("RENDER", False) or any(
        os.environ.get(name)
        for name in ("RENDER_SERVICE_ID", "RENDER_EXTERNAL_URL", "RENDER_INSTANCE_ID")
    )


def _web_scheduler_default() -> bool:
    return _running_on_render() or bool(
        os.environ.get("DATABASE_URL")
        or os.environ.get("GRID_DATABASE_URL")
        or os.environ.get("SQLALCHEMY_DATABASE_URI")
    )


def _normalize_database_uri(uri: str | None) -> str:
    if uri:
        uri = uri.strip()
        if uri.startswith("postgres://"):
            return uri.replace("postgres://", f"postgresql+{POSTGRES_DRIVER}://", 1)
        if uri.startswith("postgresql://") and "+" not in uri.split("://", 1)[0]:
            return uri.replace("postgresql://", f"postgresql+{POSTGRES_DRIVER}://", 1)
        return uri

    sqlite_path = os.environ.get("GRID_SQLITE_PATH") or str(DATA_DIR / "grid_history.sqlite3")
    return f"sqlite:///{Path(sqlite_path).resolve().as_posix()}"


def _safe_database_uri(uri: str) -> str:
    if "@" not in uri or "://" not in uri:
        return uri
    scheme, rest = uri.split("://", 1)
    return f"{scheme}://***:***@{rest.split('@', 1)[1]}"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = _normalize_database_uri(
        os.environ.get("SQLALCHEMY_DATABASE_URI")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("GRID_DATABASE_URL")
    )
    SAFE_DATABASE_URI = _safe_database_uri(SQLALCHEMY_DATABASE_URI)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    POSTGRES_DRIVER = POSTGRES_DRIVER
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": _env_int("DB_POOL_RECYCLE_SECONDS", 280),
    }
    if SQLALCHEMY_DATABASE_URI.startswith("sqlite:///"):
        SQLALCHEMY_ENGINE_OPTIONS["connect_args"] = {"check_same_thread": False}

    NIGGRID_DASHBOARD_URL = os.environ.get(
        "NIGGRID_DASHBOARD_URL", "https://www.niggrid.org/Dashboard"
    )
    NIGGRID_DISCO_URL = os.environ.get(
        "NIGGRID_DISCO_URL", "https://www.niggrid.org/DisCoLoadProfile"
    )

    GRID_SOURCE_TIMEOUT_SECONDS = _env_float("GRID_SOURCE_TIMEOUT_SECONDS", 12.0)
    GRID_SCRAPER_RETRIES = max(1, _env_int("GRID_SCRAPER_RETRIES", 2))
    GRID_SCRAPER_BACKOFF_SECONDS = _env_float("GRID_SCRAPER_BACKOFF_SECONDS", 1.5)
    GRID_CACHE_TTL_SECONDS = _env_int("GRID_CACHE_TTL_SECONDS", 60)
    GRID_CACHE_MAX_ENTRIES = max(1, _env_int("GRID_CACHE_MAX_ENTRIES", 4))

    WEB_SCHEDULER_ENABLED = _env_bool("WEB_SCHEDULER_ENABLED", _web_scheduler_default())
    HISTORY_CAPTURE_ENABLED = _env_bool("HISTORY_CAPTURE_ENABLED", True)
    HISTORY_CAPTURE_INTERVAL_SECONDS = max(
        60, _env_int("HISTORY_CAPTURE_INTERVAL_SECONDS", 1800)
    )
    HISTORY_CAPTURE_ON_STARTUP = _env_bool("HISTORY_CAPTURE_ON_STARTUP", True)
    ROLLING_AVERAGE_WINDOW = max(1, _env_int("ROLLING_AVERAGE_WINDOW", 12))
    ANALYTICS_CACHE_TTL_SECONDS = _env_int("ANALYTICS_CACHE_TTL_SECONDS", 120)
    ANALYTICS_CACHE_MAX_ENTRIES = max(1, _env_int("ANALYTICS_CACHE_MAX_ENTRIES", 32))
    MEMORY_LIMIT_MB = max(128, _env_int("MEMORY_LIMIT_MB", 512))
    OUTAGE_DROP_THRESHOLD_PERCENT = _env_float("OUTAGE_DROP_THRESHOLD_PERCENT", 35.0)
    OUTAGE_CRITICAL_MW = _env_float("OUTAGE_CRITICAL_MW", 2500.0)
    RUN_MIGRATIONS_ON_STARTUP = _env_bool("RUN_MIGRATIONS_ON_STARTUP", True)
    REQUIRE_DATABASE_ON_STARTUP = _env_bool("REQUIRE_DATABASE_ON_STARTUP", False)
    AUTO_CREATE_TABLES = _env_bool("AUTO_CREATE_TABLES", True)
    DISTRIBUTION_POWER_FACTOR = _env_float("DISTRIBUTION_POWER_FACTOR", 0.9)
    TRANSFORMER_BASE_UTILIZATION = _env_float("TRANSFORMER_BASE_UTILIZATION", 0.82)
    TRANSFORMER_WARNING_UTILIZATION_PERCENT = _env_float(
        "TRANSFORMER_WARNING_UTILIZATION_PERCENT", 85.0
    )
    TRANSFORMER_OVERLOAD_UTILIZATION_PERCENT = _env_float(
        "TRANSFORMER_OVERLOAD_UTILIZATION_PERCENT", 95.0
    )
    SETTLEMENT_GROWTH_BASE_PERCENT = _env_float("SETTLEMENT_GROWTH_BASE_PERCENT", 3.8)

    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    API_NAME = "Nigeria Power Grid Monitor API"
    API_VERSION = os.environ.get("API_VERSION", "2.0.0")
    APP_BASE_URL = os.environ.get("APP_BASE_URL", "https://nigeriapowerdata.com").rstrip("/")
    DEPLOYMENT_ENVIRONMENT = os.environ.get("DEPLOYMENT_ENVIRONMENT", "production").strip().lower()
    SOCIAL_DEFAULT_IMAGE = os.environ.get("SOCIAL_DEFAULT_IMAGE", "/static/images/og-image.png")
    SOCIAL_IMAGE_WIDTH = _env_int("SOCIAL_IMAGE_WIDTH", 1200)
    SOCIAL_IMAGE_HEIGHT = _env_int("SOCIAL_IMAGE_HEIGHT", 630)
    TWITTER_CARD = os.environ.get("TWITTER_CARD", "summary_large_image")
    TWITTER_SITE = os.environ.get("TWITTER_SITE")
    SCHEMA_DATE_PUBLISHED = os.environ.get("SCHEMA_DATE_PUBLISHED", "2026-06-01")
    SCHEMA_DATE_MODIFIED = os.environ.get("SCHEMA_DATE_MODIFIED", "2026-07-02")
    INDEXNOW_KEY = os.environ.get(
        "INDEXNOW_KEY", "aec53615a9bfaa336c0212274ff00b0c2b9eace958a045742666ed61f0d4b97d"
    )
    INDEXNOW_ENDPOINT = os.environ.get(
        "INDEXNOW_ENDPOINT", "https://api.indexnow.org/indexnow"
    )
    INDEXNOW_ENABLED = _env_bool("INDEXNOW_ENABLED", True)
    INDEXNOW_AUTO_NOTIFY_ENABLED = _env_bool("INDEXNOW_AUTO_NOTIFY_ENABLED", _running_on_render())
    INDEXNOW_SUBMIT_TIMEOUT_SECONDS = _env_float("INDEXNOW_SUBMIT_TIMEOUT_SECONDS", 8.0)
    INDEXNOW_STARTUP_MIN_INTERVAL_SECONDS = _env_int(
        "INDEXNOW_STARTUP_MIN_INTERVAL_SECONDS", 86400
    )
    INDEXNOW_ADMIN_TOKEN = os.environ.get("INDEXNOW_ADMIN_TOKEN")
    INDEXNOW_PUBLICATION_VERSION = (
        os.environ.get("INDEXNOW_PUBLICATION_VERSION")
        or os.environ.get("RENDER_GIT_COMMIT")
        or os.environ.get("SOURCE_VERSION")
        or API_VERSION
    )
    CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "hello@nigeriapowerdata.com")
    RESEARCH_EMAIL = os.environ.get("RESEARCH_EMAIL", CONTACT_EMAIL)
    ADS_EMAIL = os.environ.get("ADS_EMAIL", CONTACT_EMAIL)
    RESEARCH_CONTENT_DIR = os.environ.get("RESEARCH_CONTENT_DIR")
    GEOGRAPHY_DATASET_PATH = os.environ.get("GEOGRAPHY_DATASET_PATH")
    AD_RENDER_MODE = os.environ.get("AD_RENDER_MODE", "placeholder").strip().lower()
    if AD_RENDER_MODE not in {"placeholder", "adsense"}:
        AD_RENDER_MODE = "placeholder"
    AD_PLACEHOLDER_LABELS_ENABLED = _env_bool(
        "AD_PLACEHOLDER_LABELS_ENABLED", not _running_on_render()
    )

    GRID_STRESS_CRITICAL_MW = _env_float("GRID_STRESS_CRITICAL_MW", 3000.0)
    GRID_STRESS_STRESSED_MW = _env_float("GRID_STRESS_STRESSED_MW", 4500.0)
    GRID_STRESS_STABLE_MW = _env_float("GRID_STRESS_STABLE_MW", 5500.0)

    # Account and billing features remain opt-in; production payments are blocked.
    ACCOUNTS_ENABLED = _env_bool("ACCOUNTS_ENABLED", False)
    SUBSCRIPTIONS_ENABLED = _env_bool("SUBSCRIPTIONS_ENABLED", False)
    PREMIUM_GATING_ENABLED = _env_bool("PREMIUM_GATING_ENABLED", False)
    PRO_PREVIEW_ENABLED = _env_bool("PRO_PREVIEW_ENABLED", True)
    PAYSTACK_TEST_CHECKOUT_ENABLED = _env_bool("PAYSTACK_TEST_CHECKOUT_ENABLED", False)
    BILLING_ENVIRONMENT = os.environ.get("BILLING_ENVIRONMENT", "disabled")
    PAYSTACK_SANDBOX_ORIGIN = os.environ.get("PAYSTACK_SANDBOX_ORIGIN", "").rstrip("/")
    PAYSTACK_SECRET_KEY = os.environ.get("PAYSTACK_SECRET_KEY", "")
    PAYSTACK_NGN_PRO_PLAN_CODE = os.environ.get("PAYSTACK_NGN_PRO_PLAN_CODE", "")
    PAYSTACK_TEST_INTEGRATION_ID = os.environ.get("PAYSTACK_TEST_INTEGRATION_ID", "")
    PAYSTACK_WEBHOOK_SECRET = os.environ.get("PAYSTACK_WEBHOOK_SECRET", "")
    PAYSTACK_WEBHOOK_PREVIOUS_SECRET = os.environ.get("PAYSTACK_WEBHOOK_PREVIOUS_SECRET", "")
    PAYSTACK_WEBHOOK_ALLOW_LEGACY = _env_bool("PAYSTACK_WEBHOOK_ALLOW_LEGACY", False)
    LIVE_BILLING_ENABLED = _env_bool("LIVE_BILLING_ENABLED", False)
    USD_CHECKOUT_ENABLED = _env_bool("USD_CHECKOUT_ENABLED", False)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_REFRESH_EACH_REQUEST = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    WTF_CSRF_CHECK_DEFAULT = False  # Explicitly protect only the new account blueprint.
    WTF_CSRF_TIME_LIMIT = 3600
    AUTH_TRUST_PROXY_HOPS = max(0, min(3, _env_int("AUTH_TRUST_PROXY_HOPS", 0)))
    AUTH_EMAIL_ENABLED = _env_bool("AUTH_EMAIL_ENABLED", False)
    AUTH_EMAIL_BACKEND = os.environ.get("AUTH_EMAIL_BACKEND", "smtp").strip().lower()
    AUTH_RESEND_API_KEY = os.environ.get("AUTH_RESEND_API_KEY", "")
    AUTH_EMAIL_VERIFICATION_REQUIRED = _env_bool("AUTH_EMAIL_VERIFICATION_REQUIRED", True)
    AUTH_SMTP_HOST = os.environ.get("AUTH_SMTP_HOST", "")
    AUTH_SMTP_PORT = _env_int("AUTH_SMTP_PORT", 587)
    AUTH_SMTP_USERNAME = os.environ.get("AUTH_SMTP_USERNAME", "")
    AUTH_SMTP_PASSWORD = os.environ.get("AUTH_SMTP_PASSWORD", "")
    AUTH_MAIL_FROM = os.environ.get("AUTH_MAIL_FROM", "")
