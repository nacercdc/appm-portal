from .base import *  # noqa: F401, F403

DEBUG = True
SECRET_KEY = "dev-insecure-key-do-not-use-in-production"
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

DEFAULT_FILE_STORAGE = "django.core.files.storage.FileSystemStorage"
MEDIA_URL  = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

INSTALLED_APPS += ["debug_toolbar"]  # noqa: F405
MIDDLEWARE  = ["debug_toolbar.middleware.DebugToolbarMiddleware"] + MIDDLEWARE  # noqa: F405
INTERNAL_IPS = ["127.0.0.1"]

CELERY_TASK_ALWAYS_EAGER = True   # run tasks synchronously in dev
AXES_ENABLED = False
