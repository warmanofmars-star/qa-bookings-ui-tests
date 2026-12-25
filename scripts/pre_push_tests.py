"""Pre-push хук: прогон всех тестов перед git push.

Запускает pre-commit (стадия pre-push). Скрипт использует только стандартную
библиотеку: его исполняет служебный Python хука, а не .venv проекта. Сами тесты
он запускает Python'ом из .venv проекта, поэтому venv не нужно активировать:
push работает из обычного PowerShell, Git Bash, macOS Terminal и Git в PyCharm.

Порядок работы:
1. Найти Python в .venv проекта.
2. Проверить, что UI-стенд отвечает на /ready. Нет — понятное сообщение и отказ.
3. Запустить python -m pytest -q на адресе стенда по умолчанию.
"""

import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent


def load_base_url():
    """Адрес стенда по умолчанию из config.py проекта.

    BASE_URL из терминала на push влиять не должен, поэтому убираем его
    до импорта config. Тесты ниже запускаются с этим же окружением,
    значит, тоже пойдут на адрес по умолчанию.
    """
    os.environ.pop("BASE_URL", None)
    sys.path.insert(0, str(PROJECT_DIR))
    import config

    return config.BASE_URL


def find_venv_python():
    """Python из .venv проекта: Windows — Scripts/python.exe, macOS/Linux — bin/python."""
    for candidate in (
        PROJECT_DIR / ".venv" / "Scripts" / "python.exe",
        PROJECT_DIR / ".venv" / "bin" / "python",
    ):
        if candidate.is_file():
            return candidate
    return None


def stand_problem(base_url):
    """None, если стенд готов (/ready отвечает 200); иначе — описание проблемы."""
    url = f"{base_url}/ready"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            response.read()
    except urllib.error.HTTPError as error:
        return f"{url} -> HTTP {error.code}"
    except OSError as error:  # сюда входят и URLError, и таймаут
        reason = getattr(error, "reason", error)
        return f"{url} недоступен ({reason})"
    return None


def fail(lines):
    print("\n".join(["", "PUSH ОСТАНОВЛЕН pre-push хуком (тесты).", *lines, ""]))
    return 1


def main():
    python = find_venv_python()
    if python is None:
        return fail(
            [
                f"Не найден Python окружения проекта: {PROJECT_DIR / '.venv'}",
                "Создайте окружение и установите зависимости: docs/development.md, «Установка».",
            ]
        )

    base_url = load_base_url()
    problem = stand_problem(base_url)
    if problem:
        return fail(
            [
                "UI-стенд QA Bookings не готов — тесты прогнать нельзя:",
                f"  - {problem}",
                "",
                "Как поднять стенд (из корня проекта):",
                "  docker compose -f env/compose.yaml up -d --wait",
                "и повторите git push.",
                "",
                "Если push без тестов нужен осознанно (например, правка только документации):",
                "  git push --no-verify",
            ]
        )

    print(f"Стенд {base_url} доступен. Запуск тестов: {python} -m pytest -q", flush=True)
    result = subprocess.run([str(python), "-m", "pytest", "-q"], cwd=PROJECT_DIR, check=False)
    if result.returncode != 0:
        return fail(
            [
                "Тесты не прошли — исправьте падения и повторите git push.",
                "Если в ошибке сказано, что не найден браузер, установите его (в .venv проекта):",
                "  python -m playwright install chromium",
                "Осознанно запушить с красными тестами: git push --no-verify",
            ]
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
