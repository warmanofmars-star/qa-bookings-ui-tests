"""Настройки тестов: адрес приложения и учебные пользователи."""

import os

# Другой адрес задаётся переменной окружения BASE_URL.
BASE_URL = os.getenv("BASE_URL", "http://localhost:8091")

# name — имя на экране, в шапке после входа.
USER = {"email": "anna@qabookings.test", "password": "Anna123!", "name": "Anna Levi"}
ADMIN = {"email": "admin@qabookings.test", "password": "Admin123!", "name": "Hotel Admin"}
