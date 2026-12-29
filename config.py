"""Настройки тестов: адреса приложения и базы, пользователи, номер процесса с -n."""

import os

# Стенды: адрес приложения, адрес и имя базы. Порты и базы — те же, что в env/.
STANDS = {
    "main": ("http://localhost:8091", "mongodb://localhost:27028", "qa_bookings_ui"),
    "rc": ("http://localhost:8092", "mongodb://localhost:27029", "qa_bookings_ui_rc"),
}
# Стенд выбирает переменная окружения STAND, без неё — основной.
STAND = os.getenv("STAND") or "main"
if STAND not in STANDS:
    # Не исключение pytest: config читает и скрипт pre-push, у которого pytest нет.
    raise SystemExit(f"STAND={STAND}: такого стенда нет. Возможные значения: {', '.join(STANDS)}")
_base_url, _mongo_url, _mongo_db = STANDS[STAND]

# BASE_URL, MONGO_URL и MONGO_DB важнее, чем STAND.
BASE_URL = os.getenv("BASE_URL", _base_url)

# Параллельный запуск (pytest-xdist): имя процесса — gw0, gw1…, без -n — пустая строка.
WORKER = os.getenv("PYTEST_XDIST_WORKER", "")
PROCESS = int(WORKER.removeprefix("gw") or 0)  # номер процесса с нуля
PROCESSES = int(os.getenv("PYTEST_XDIST_WORKER_COUNT", "1"))  # сколько их всего


def own_user(login, password, name):
    """Пользователь этого процесса: anna, а в параллельном запуске anna.gw0, anna.gw1…"""
    if WORKER:
        login, name = f"{login}.{WORKER}", f"{name} {WORKER}"
    # name — имя на экране, в шапке после входа.
    return {"email": f"{login}@qabookings.test", "password": password, "name": name}


USER = own_user("anna", "Anna123!", "Anna Levi")
# Второй обычный пользователь: его брони для USER чужие.
OTHER_USER = own_user("mark", "Mark123!", "Mark Cohen")
# Администратор один на все процессы: зарегистрировать второго нельзя.
ADMIN = {"email": "admin@qabookings.test", "password": "Admin123!", "name": "Hotel Admin"}

# База стенда нужна только для уборки пользователей, которых создал тест (db/users_db.py).
MONGO_URL = os.getenv("MONGO_URL", _mongo_url)
MONGO_DB = os.getenv("MONGO_DB", _mongo_db)
