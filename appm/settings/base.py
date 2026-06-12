from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "False") == "True"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost").split(",")

# ── Auth ────────────────────────────────────────────────────────
AUTH_USER_MODEL = "members.User"  # CRITICAL: set before first migration

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

# ── Apps ────────────────────────────────────────────────────────
INSTALLED_APPS = [
    # Django built-ins
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "django_fsm",
    "django_otp",
    "django_otp.plugins.otp_totp",
    "axes",
    "django_celery_beat",
    "storages",
    "rosetta",
    # APPM apps — ORDER MATTERS: members first (custom User)
    "members",
    "agreements",
    "catalogue",
    "planning",
    "inquiries",
    "quotations",
    "funding",
    "orders",
    "shipments",
    "receipts",
    "complaints",
    "documents",
    "notifications",
    "workflow",
    "reporting",
    # REST API
    "rest_framework",
    "rest_framework.authtoken",
    "api",
    # MS Portal frontend
    "portal",
]

# ── Django REST Framework ────────────────────────────────────────────────────
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "appm.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
            ],
        },
    },
]

WSGI_APPLICATION = "appm.wsgi.application"

# ── Database ────────────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME":     os.environ.get("DB_NAME",     "appm"),
        "USER":     os.environ.get("DB_USER",     "appm"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "appm"),
        "HOST":     os.environ.get("DB_HOST",     "db"),
        "PORT":     os.environ.get("DB_PORT",     "5432"),
    }
}

# ── Password validation ─────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ── Internationalisation ────────────────────────────────────────
LANGUAGE_CODE = "en"
TIME_ZONE     = "UTC"
USE_I18N      = True
USE_TZ        = True

from django.utils.translation import gettext_lazy as _  # noqa: E402
LANGUAGES = [
    ("en", _("English")),
    ("fr", _("French")),
    ("pt", _("Portuguese")),
]
LOCALE_PATHS = [BASE_DIR / "locale"]

# ── Static / Media ──────────────────────────────────────────────
STATIC_URL       = "/static/"
STATIC_ROOT      = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

# ── Email ───────────────────────────────────────────────────────
EMAIL_BACKEND  = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST     = os.environ.get("EMAIL_HOST",     "smtp.sendgrid.net")
EMAIL_PORT     = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS  = True
EMAIL_HOST_USER     = os.environ.get("EMAIL_HOST_USER",     "apikey")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL  = os.environ.get("DEFAULT_FROM_EMAIL",  "noreply@appm.africacdc.org")

# ── Celery ──────────────────────────────────────────────────────
CELERY_BROKER_URL         = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND     = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_TIMEZONE           = "UTC"
CELERY_BEAT_SCHEDULER     = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_TASK_ALWAYS_EAGER  = False

# ── Azure Blob Storage ──────────────────────────────────────────
AZURE_ACCOUNT_NAME   = os.environ.get("AZURE_ACCOUNT_NAME", "devstoreaccount1")
AZURE_ACCOUNT_KEY    = os.environ.get("AZURE_ACCOUNT_KEY", "")
AZURE_CUSTOM_DOMAIN  = os.environ.get("AZURE_CUSTOM_DOMAIN", "")
AZURE_CONTAINER      = os.environ.get("AZURE_CONTAINER", "appm-media")

DEFAULT_FILE_STORAGE = "storages.backends.azure_storage.AzureStorage"
MEDIA_URL            = f"https://{AZURE_CUSTOM_DOMAIN}/{AZURE_CONTAINER}/"

# ── django-axes (brute-force lockout) ───────────────────────────
AXES_FAILURE_LIMIT        = 5
AXES_COOLOFF_TIME         = 1   # hours
AXES_LOCKOUT_TEMPLATE     = "axes/lockout.html"
AXES_RESET_ON_SUCCESS     = True

# ── Session ─────────────────────────────────────────────────────
SESSION_COOKIE_AGE     = 1800   # 30 minutes (NFR-SEC-006)
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SECURE  = True
CSRF_COOKIE_SECURE     = True

# ── 2FA ─────────────────────────────────────────────────────────
OTP_TOTP_ISSUER = os.environ.get("OTP_TOTP_ISSUER", "APPM")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ── MS Portal auth redirects ─────────────────────────────────────
LOGIN_URL          = "/ms/login/"
LOGIN_REDIRECT_URL = "/ms/"
LOGOUT_REDIRECT_URL = "/ms/login/"
