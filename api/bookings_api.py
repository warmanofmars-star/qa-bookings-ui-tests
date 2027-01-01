"""Маленький клиент API: подготовка, уборка и проверочное чтение.

Контракт API здесь не проверяется, это делает проект qa-bookings-api-tests.
"""

import requests

TIMEOUT = 10  # секунд на один запрос


def register_if_missing(base_url, user):
    """Зарегистрировать пользователя, если войти под ним нельзя."""
    login = {"email": user["email"], "password": user["password"]}
    response = requests.post(f"{base_url}/api/auth/login", json=login, timeout=TIMEOUT)
    if response.status_code == 401:
        response = requests.post(f"{base_url}/api/auth/register", json=user, timeout=TIMEOUT)
    if not response.ok:
        raise RuntimeError(f"{user['email']} -> {response.status_code}: {response.text}")


def can_log_in(base_url, user):
    """Пускает ли сервер с этими e-mail и паролем: так видно, создан ли пользователь."""
    login = {"email": user["email"], "password": user["password"]}
    response = requests.post(f"{base_url}/api/auth/login", json=login, timeout=TIMEOUT)
    if response.status_code not in (200, 400, 401):
        raise RuntimeError(f"{user['email']} -> {response.status_code}: {response.text}")
    return response.ok


def database_name(base_url):
    """Имя базы, с которой работает стенд."""
    response = requests.get(f"{base_url}/api/info", timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()["database"]


class BookingsApi:
    """Клиент от имени одного пользователя, вход выполняется при создании."""

    def __init__(self, base_url, user):
        self.base_url = base_url
        self.session = requests.Session()
        # Новое соединение на каждый запрос. Сервер закрывает простаивающее примерно через 6 секунд,
        # и запрос, ушедший в этот момент, обрывается: так срывалась уборка после упавших тестов.
        self.session.headers["Connection"] = "close"
        login = self._send(
            "POST", "/api/auth/login", json={"email": user["email"], "password": user["password"]}
        )
        self.session.headers["Authorization"] = f"Bearer {login['accessToken']}"

    def _send(self, method, path, **kwargs):
        response = self.session.request(method, self.base_url + path, timeout=TIMEOUT, **kwargs)
        if not response.ok:
            raise RuntimeError(f"{method} {path} -> {response.status_code}: {response.text}")
        return response.json() if response.content else None

    def create(self, data):
        return self._send("POST", "/api/bookings", json=data)

    def last_bookings(self):
        """Последние 100 созданных броней, которые видит пользователь."""
        params = {"sort": "-createdAt", "limit": 100}
        return self._send("GET", "/api/bookings", params=params)["items"]

    def find_by_tag(self, tag):
        """Брони с меткой теста в name или email.

        По name ищет сервер, поэтому такие брони найдутся, сколько бы новых ни появилось после них.
        Поиска по email в API нет: если метка только там, бронь должна быть среди последних 100.
        """
        found = [b for b in self.last_bookings() if tag in b["name"] or tag in b["email"]]
        ids = {booking["id"] for booking in found}
        by_name = self._send("GET", "/api/bookings", params={"name": tag, "limit": 100})["items"]
        return found + [b for b in by_name if tag in b["name"] and b["id"] not in ids]

    def created_at(self, booking_id):
        """Время создания из самой брони, а не из списка."""
        return self._send("GET", f"/api/bookings/{booking_id}")["createdAt"]

    def _set_status(self, booking_id, status):
        return self._send("PATCH", f"/api/bookings/{booking_id}/status", json={"status": status})

    def confirm(self, booking_id):
        return self._set_status(booking_id, "confirmed")

    def cancel(self, booking_id):
        return self._set_status(booking_id, "cancelled")

    def delete(self, booking_id):
        self._send("DELETE", f"/api/bookings/{booking_id}")

    def free_rooms(self, check_in, check_out):
        """Номера комнат, свободных на эти даты."""
        params = {"checkIn": check_in, "checkOut": check_out}
        rooms = self._send("GET", "/api/rooms/availability", params=params)["items"]
        return [room["number"] for room in rooms]

    def server_today(self):
        """Дата сервера YYYY-MM-DD: с ней сравнивается заезд (BR-02)."""
        return self._send("GET", "/api/info")["today"]
