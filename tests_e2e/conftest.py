"""Запуск справжнього сервера uvicorn для e2e-тестів (окремий процес, вільний порт)."""
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def base_url():
    port = free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "mur.api:app", "--app-dir", "src",
         "--port", str(port), "--log-level", "warning"],
        cwd=ROOT,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(50):                                # чекаємо, поки сервер підніметься
        try:
            urllib.request.urlopen(f"{url}/health", timeout=0.5)
            break
        except OSError:
            time.sleep(0.1)
    else:
        server.kill()
        pytest.fail("uvicorn не стартував за 5 секунд")
    yield url
    server.terminate()
    server.wait(timeout=5)
