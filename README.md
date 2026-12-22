# QA Bookings UI tests

UI-тесты QA Bookings на Python: Playwright + pytest.

## Один раз

    python -m pip install -r requirements.txt
    python -m playwright install chromium

## Перед работой

    docker compose -f env/compose.yaml up -d --wait

Приложение: http://localhost:8091

## Запуск тестов

    python -m pytest                        все тесты, без окна браузера
    python -m pytest --headed --slowmo 500  с окном, замедленно
    python -m pytest tests/test_login.py    один файл

Windows: если запуск с --headed падает с exitCode=3236495362, окно блокирует
Smart App Control. Откройте тесты в Edge (движок тот же, Chromium):

    python -m pytest --headed --browser-channel msedge

## После работы

    docker compose -f env/compose.yaml stop

## Восстановить контрольную точку

    python tools/restore_checkpoint.py путь/к/CP-1B.zip

Ваши изменённые файлы перед заменой копируются в папку _backup.
