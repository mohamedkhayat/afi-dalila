import pytest


@pytest.fixture(autouse=True)
def learning_db(tmp_path, monkeypatch):
    """Each Brain test gets its own empty learning store; the real one is never touched."""
    monkeypatch.setenv("AFI_LEARNING_DB", str(tmp_path / "learning.db"))
    monkeypatch.delenv("AFI_LLM_FAKE", raising=False)
    monkeypatch.delenv("AFI_LLM_API_KEY", raising=False)
