import os
import importlib


def test_base_url_defaults_to_localhost():
    os.environ.pop("APP_BASE_URL", None)
    import src.ui.app as ui_app
    importlib.reload(ui_app)
    assert ui_app.BASE_URL == "http://localhost:8000"


def test_base_url_reads_from_env_var():
    os.environ["APP_BASE_URL"] = "http://custom-host:9000"
    import src.ui.app as ui_app
    importlib.reload(ui_app)
    assert ui_app.BASE_URL == "http://custom-host:9000"
    os.environ.pop("APP_BASE_URL", None)
