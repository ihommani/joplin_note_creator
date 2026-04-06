# tests/integration/conftest.py
import os
import pytest


def pytest_configure(config):
    """Register the integration marker."""
    config.addinivalue_line(
        "markers", "integration: requires real external services (like Joplin)"
    )


def pytest_collection_modifyitems(config, items):
    """Skip integration tests unless JOPLIN_INTEGRATION env var is set."""
    if os.environ.get("JOPLIN_INTEGRATION") != "1":
        skip_integration = pytest.mark.skip(reason="Set JOPLIN_INTEGRATION=1 to run")
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(skip_integration)
