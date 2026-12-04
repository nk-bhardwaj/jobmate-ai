from app.core.config import Settings


def test_config_defaults():
    """Default settings values must match the configured defaults."""
    settings = Settings(_env_file=None)
    assert settings.app_name == "JobMate AI"
    assert settings.app_version == "0.1.0"
    assert settings.debug is False
    assert settings.host == "0.0.0.0"
    assert settings.port == 8000
    assert settings.openai_api_key is None


def test_env_var_override_app_name(monkeypatch):
    monkeypatch.setenv("APP_NAME", "JobMate AI Test")
    settings = Settings(_env_file=None)
    assert settings.app_name == "JobMate AI Test"


def test_env_var_override_debug_true(monkeypatch):
    monkeypatch.setenv("DEBUG", "true")
    settings = Settings(_env_file=None)
    assert settings.debug is True


def test_env_var_override_port(monkeypatch):
    monkeypatch.setenv("PORT", "9000")
    settings = Settings(_env_file=None)
    assert settings.port == 9000


def test_env_var_case_insensitive(monkeypatch):
    monkeypatch.setenv("app_version", "9.9.9")
    settings = Settings(_env_file=None)
    assert settings.app_version == "9.9.9"


def test_openai_api_key_none_by_default():
    settings = Settings(_env_file=None)
    assert settings.openai_api_key is None
