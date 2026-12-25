"""Настройки тестов: адрес приложения и учебные пользователи."""

import os

# Другой адрес задаётся переменной окружения BASE_URL.
BASE_URL = os.getenv("BASE_URL", "http://localhost:8091")

USER = {"email": "anna@qabookings.test", "password": "Anna123!"}
ADMIN = {"email": "admin@qabookings.test", "password": "Admin123!"}
