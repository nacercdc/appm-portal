"""Root pytest conftest — shared fixtures."""
import django
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "appm.settings.test")


def pytest_configure(config):
    os.environ.setdefault("DB_HOST", "localhost")
    os.environ.setdefault("DB_NAME", "appm_test")
    os.environ.setdefault("DB_USER", "appm")
    os.environ.setdefault("DB_PASSWORD", "appm")
