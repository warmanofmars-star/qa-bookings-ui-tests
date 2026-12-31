"""Сбои сервера и сети на одной странице: какой запрос сломать или задержать и как.

    with broken(page, LOAD_STATISTICS, HTTP_500):
        header.open_section("Статистика")  # этот запрос получит 500
    statistics.refresh()  # после блока сервер снова отвечает

Ломается только названный запрос, остальные идут на настоящий сервер. Если внутри блока
запрос не отправлен, тест падает: иначе он проверял бы работу без сбоя.
Когда ответ подделывать можно, а когда нет — docs/development.md, «Сбои сервера и сети».
"""

import re
import time
from contextlib import contextmanager
from typing import NamedTuple
from urllib.parse import urlsplit


class ApiRequest(NamedTuple):
    method: str
    path: str  # регулярное выражение для всего пути, без параметров после «?»

    def has_path(self, url):
        return re.fullmatch(self.path, urlsplit(url).path) is not None

    def is_answered_by(self, response):
        """Это ответ именно на такой запрос: условие для page.expect_response."""
        return response.request.method == self.method and self.has_path(response.url)


# --- Какой запрос ---

LOG_IN = ApiRequest("POST", "/api/auth/login")
REGISTER = ApiRequest("POST", "/api/auth/register")
CHECK_LOGIN = ApiRequest("GET", "/api/auth/me")  # сохранённый вход при открытии приложения
LOAD_INFO = ApiRequest("GET", "/api/info")
LOAD_ROOMS = ApiRequest("GET", "/api/rooms")
SEARCH_ROOMS = ApiRequest("GET", "/api/rooms/availability")
LOAD_BOOKINGS = ApiRequest("GET", "/api/bookings")
LOAD_BOOKING = ApiRequest("GET", "/api/bookings/[^/]+")
CREATE_BOOKING = ApiRequest("POST", "/api/bookings")
EDIT_BOOKING = ApiRequest("PUT", "/api/bookings/[^/]+")
CHANGE_STATUS = ApiRequest("PATCH", "/api/bookings/[^/]+/status")
DELETE_BOOKING = ApiRequest("DELETE", "/api/bookings/[^/]+")
LOAD_STATISTICS = ApiRequest("GET", "/api/statistics")
ORDER_REPORT = ApiRequest("POST", "/api/reports")
CHECK_REPORT = ApiRequest("GET", "/api/reports/[^/]+")
DOWNLOAD_REPORT = ApiRequest("GET", "/api/reports/[^/]+/download")


# --- Какой сбой ---


def error_answer(status, code, message):
    """Ответ с ошибкой в формате BR-11, код — из openapi.yaml."""
    body = {"error": {"code": code, "message": message, "details": []}}
    return lambda route: route.fulfill(status=status, json=body)


HTTP_500 = error_answer(500, "INTERNAL_ERROR", "Internal server error")
HTTP_503 = error_answer(503, "SERVICE_UNAVAILABLE", "Service unavailable")

HTML_TEXT = "Proxy error page"


def html_502(route):
    """Так отвечает не приложение, а прокси перед ним: HTML вместо JSON."""
    body = f"<html><body><h1>{HTML_TEXT}</h1></body></html>"
    route.fulfill(status=502, content_type="text/html", body=body)


def connection_lost(route):
    """Обрыв сети: запрос до сервера не дошёл."""
    route.abort("connectionreset")


def answer_lost(route):
    """Сервер выполнил запрос, а ответ до страницы не дошёл."""
    response = route.fetch()
    assert response.ok, f"Сервер не выполнил запрос: {response.status} {response.text()}"
    route.abort("connectionreset")


def no_answer(route):
    """Запрос отправлен, а ответа всё нет."""


# Два самых разных сбоя, оба в формате параметров теста: ответ с ошибкой и ответа нет совсем.
ERROR_OR_NO_NETWORK = {"argvalues": [HTTP_500, connection_lost], "ids": ["500", "no_network"]}


@contextmanager
def broken(page, request: ApiRequest, failure, times=None):
    """Внутри блока запрос request этой страницы получает сбой failure.

    times — сколько первых запросов сломать, без него — все.
    """
    sent = []

    def handle(route):
        if route.request.method != request.method or len(sent) == times:
            route.fallback()
            return
        sent.append(route.request.url)
        failure(route)

    page.route(request.has_path, handle)
    try:
        yield
    finally:
        page.unroute(request.has_path, handle)
    assert sent, f"Сбой не сработал: запрос {request.method} {request.path} не отправлен"


# --- Поздний ответ ---

HOLD_TIMEOUT = 30  # секунд, как обычный предел ожидания в Playwright


def is_sent(request):
    """Условие для page.expect_request."""
    return lambda sent: sent.method == request.method and request.has_path(sent.url)


def hold_first(page, request):
    """Первый такой запрос ждёт в списке, пока тест его не отпустит. Остальные идут как обычно."""
    held = []

    def hold(route):
        if held or route.request.method != request.method:
            route.fallback()
        else:
            held.append(route)

    page.route(request.has_path, hold)
    return held


def wait_held(page, held):
    """Дождаться, пока обработчик положит запрос в список held, и вернуть первый из них.

    page.expect_request для этого не годится: событие request приходит раньше вызова обработчика.
    """
    deadline = time.monotonic() + HOLD_TIMEOUT
    while not held:
        assert time.monotonic() < deadline, f"Запрос не перехвачен за {HOLD_TIMEOUT} с"
        page.wait_for_timeout(10)  # обработчики вызываются только во время работы Playwright
    return held[0]


def release(page, route, send):
    """Отпустить запрос через send(route), дождаться, пока ответ дойдёт, и вернуть его."""
    with page.expect_event("requestfinished", lambda request: request == route.request):
        send(route)
    # Два кадра: приложение успело бы отреагировать на ответ.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    return route.request.response()
