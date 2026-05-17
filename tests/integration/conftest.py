# tests/integration/conftest.py
import os
import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: requires real external services (like Joplin)"
    )
    config.addinivalue_line(
        "markers", "patreon_integration: requires Patreon auth and PATREON_TEST_URL"
    )


def pytest_collection_modifyitems(config, items):
    if os.environ.get("JOPLIN_INTEGRATION") != "1":
        skip_integration = pytest.mark.skip(reason="Set JOPLIN_INTEGRATION=1 to run")
        for item in items:
            if "integration" in item.keywords and "patreon_integration" not in item.keywords:
                item.add_marker(skip_integration)

    if os.environ.get("PATREON_INTEGRATION") != "1":
        skip_patreon = pytest.mark.skip(reason="Set PATREON_INTEGRATION=1 to run")
        for item in items:
            if "patreon_integration" in item.keywords:
                item.add_marker(skip_patreon)
