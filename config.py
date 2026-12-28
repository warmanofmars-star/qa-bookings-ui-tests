"""Настройки тестов: адреса приложения и базы, пользователи, номер процесса с -n."""

import os

# Другой адрес задаётся переменной окружения BASE_URL.
BASE_URL = os.getenv("BASE_URL", "http://localhost:8091")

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
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27028")
MONGO_DB = os.getenv("MONGO_DB", "qa_bookings_ui")
