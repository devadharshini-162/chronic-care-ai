from app.core.config import Settings, get_settings


def test_settings_defaults() -> None:
    settings = Settings()
    assert settings.app_name == "ChronicCare Research Prototype"
    assert settings.app_version == "0.1.0"
    assert settings.protocol_version == "1.0"
    assert settings.environment == "development"
    assert settings.debug is False
    assert settings.log_level == "INFO"


def test_settings_env_override(monkeypatch) -> None:
    monkeypatch.setenv("CHRONICCARE_ENVIRONMENT", "testing")
    monkeypatch.setenv("CHRONICCARE_LOG_LEVEL", "DEBUG")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.environment == "testing"
        assert settings.log_level == "DEBUG"
    finally:
        get_settings.cache_clear()
