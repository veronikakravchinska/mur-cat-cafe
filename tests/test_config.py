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


def _dotenv(tmp_path, monkeypatch, text):
    # load_dotenv пише прямо в os.environ — реєструємо змінні в monkeypatch, щоб він їх прибрав
    for name in ("TELEGRAM_BOT_TOKEN", "DATABASE_URL"):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    (tmp_path / ".env").write_text(text, encoding="utf-8")


def test_dotenv_from_working_directory_is_read(monkeypatch, tmp_path):
    # ЛР4: жоден тест не читав .env — mutmut замінював find_dotenv(usecwd=True) і ніхто не помічав
    _dotenv(tmp_path, monkeypatch, f"TELEGRAM_BOT_TOKEN={TEST_TOKEN}\nDATABASE_URL=sqlite:///cats.db\n")
    config = load_config()
    assert config["TELEGRAM_BOT_TOKEN"] == TEST_TOKEN
    assert config["DATABASE_URL"] == "sqlite:///cats.db"


def test_environment_wins_over_dotenv(monkeypatch, tmp_path):
    _dotenv(tmp_path, monkeypatch, "TELEGRAM_BOT_TOKEN=from-file\nDATABASE_URL=sqlite:///file.db\n")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///from-env.db")
    assert load_config()["DATABASE_URL"] == "sqlite:///from-env.db"


def test_all_missing_variables_in_exact_message():
    with pytest.raises(SystemExit) as exc:
        load_config()
    assert str(exc.value) == ("Не задано змінні середовища: TELEGRAM_BOT_TOKEN, DATABASE_URL. "
                              "Скопіюйте .env.example у .env і заповніть значення.")
