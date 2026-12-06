import pytest

from mur.config import load_config

# явно тестовий токен з нулів у форматі бота; точковий виняток для одного рядка
TEST_TOKEN = "0000000000:MUR00000000000000000000000000000000"  # gitleaks:allow


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch, tmp_path):
    # тести не повинні читати локальний .env розробника
    monkeypatch.chdir(tmp_path)
    for name in ("TELEGRAM_BOT_TOKEN", "DATABASE_URL", "APP_ENV"):
        monkeypatch.delenv(name, raising=False)


def test_token_from_env(monkeypatch):
    token = TEST_TOKEN
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    config = load_config()
    assert config["TELEGRAM_BOT_TOKEN"] == token
    assert config["APP_ENV"] == "development"


def test_missing_variable_stops_app_without_printing_values(monkeypatch, capsys):
    token = TEST_TOKEN
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", token)
    with pytest.raises(SystemExit) as exc:
        load_config()
    message = str(exc.value)
    assert "DATABASE_URL" in message
    assert token not in message
    assert token not in capsys.readouterr().out
