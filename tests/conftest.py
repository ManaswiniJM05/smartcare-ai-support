import os
import tempfile

import pytest

os.environ["AI_PROVIDER"] = "none"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setattr("config.DATABASE", str(db_file))
    import config
    config.DATABASE = str(db_file)

    import app as app_module
    app_module.config.DATABASE = str(db_file)
    application = app_module.create_app({"DATABASE": str(db_file), "TESTING": True})
    application.config["DATABASE"] = str(db_file)
    return application.test_client()
