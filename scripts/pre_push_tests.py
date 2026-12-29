"""Pre-push хук: прогон всех тестов перед git push.

Запускает pre-commit (стадия pre-push). Скрипт использует только стандартную
библиотеку: его исполняет служебный Python хука, а не .venv проекта. Сами тесты
он запускает Python'ом из .venv проекта, поэтому venv не нужно активировать:
push работает из обычного PowerShell, Git Bash, macOS Terminal и Git в PyCharm.

Порядок работы:
1. Найти Python в .venv проекта.
2. Проверить, что UI-стенд отвечает на /ready. Нет — понятное сообщение и отказ.
3. Запустить тесты на адресе стенда по умолчанию: сначала параллельно, затем отдельно тесты
   с маркером serial. Второй запуск выполняется, даже если упал первый.
"""

import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
PROCESSES = 6  # замеры — docs/development.md, «Параллельный запуск»
# Название запуска и параметры pytest. Своя папка у второго: иначе он удалил бы trace первого.
RUNS = [
    ("параллельные тесты", ["-n", str(PROCESSES)]),
    ("тесты serial", ["-m", "serial", "--output", "test-results/serial"]),
]


def load_base_url():
    """Адрес стенда по умолчанию из config.py проекта.

    STAND, BASE_URL и адрес базы из терминала на push влиять не должны, поэтому убираем их
    до импорта config. Тесты ниже запускаются с этим же окружением,
    значит, тоже пойдут на адрес по умолчанию.
    """
    for name in ("STAND", "BASE_URL", "MONGO_URL", "MONGO_DB"):
        os.environ.pop(name, None)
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

    print(f"Стенд {base_url} доступен. Python: {python}", flush=True)
    failed = []
    for name, options in RUNS:
        print(f"\nЗапуск: {name} — python -m pytest -q {' '.join(options)}", flush=True)
        command = [str(python), "-m", "pytest", "-q", *options]
        if subprocess.run(command, cwd=PROJECT_DIR, check=False).returncode != 0:
            failed.append(name)
    if failed:
        return fail(
            [
                f"Не прошли: {', '.join(failed)}. Исправьте падения и повторите git push.",
                "Если в ошибке сказано, что не найден браузер, установите его (в .venv проекта):",
                "  python -m playwright install chromium",
                "Осознанно запушить с красными тестами: git push --no-verify",
            ]
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
