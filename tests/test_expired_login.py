"""Истёкший вход (§8): токен испорчен, и сервер сам отвечает 401.

Просроченный и неверный токен по §8 дают одинаковый ответ, поэтому ждать час не нужно.
Токен портится только в запросах своей страницы, общий вход остаётся рабочим.
"""

import copy
import re

import pytest
from playwright.sync_api import expect

from checks import expect_logged_out, expect_status_and_actions
from config import ADMIN, USER
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.notification import ErrorNotification
from pages.reports_page import ReportsPage
from pages.rooms_page import RoomsPage
from pages.statistics_page import StatisticsPage

API = "**/api/**"
STATISTICS_VALUES = 8  # всего, три статуса, выручка, три категории


def break_token(text):
    """Заменить подпись токена (третью часть JWT), остальное не трогать."""
    return re.sub(r"(eyJ[\w-]+\.[\w-]+)\.[\w-]+", r"\1.broken-signature", text)


def expire_login(page):
    """С этого момента запросы страницы уходят на настоящий сервер с испорченным токеном."""

    def send_with_broken_token(route):
        headers = route.request.headers
        if "authorization" in headers:
            headers = {**headers, "authorization": break_token(headers["authorization"])}
        route.continue_(headers=headers)

    # Первая загрузка страницы должна пройти ещё с рабочим токеном.
    expect(BookingsPage(page).counter).to_contain_text("Показано")
    page.route(API, send_with_broken_token)


def expect_unauthorized(page):
    """Ждать ответа сервера 401 внутри блока with."""
    return page.expect_response(lambda response: response.status == 401)


def expect_asked_to_log_in(page):
    """Показана форма входа, сказано, что нужно войти снова, данных пользователя нет."""
    expect(ErrorNotification(page).text.filter(has_text="войдите снова")).to_be_visible()
    expect_logged_out(page)


def log_in_again(page, user=USER):
    page.unroute(API)
    LoginPage(page).login(user["email"], user["password"])
    expect(Header(page).user_name).to_have_text(user["name"])


# --- Разделы ---


@pytest.mark.br("§8", "BR-08")
def test_bookings_section_asks_to_log_in(open_bookings, create_booking):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    page, row = bookings_page.page, bookings_page.row_of(booking["id"])
    expect(row.root).to_be_visible()
    Header(page).open_section("Номера")
    expire_login(page)

    with expect_unauthorized(page):
        Header(page).open_section("Бронирования")

    expect_asked_to_log_in(page)
    log_in_again(page)
    expect(row.root).to_be_visible()


@pytest.mark.br("§8", "BR-08", "BR-10")
def test_statistics_section_asks_to_log_in(create_booking, user_page):
    create_booking(USER)  # числа точно не нулевые
    header = Header(user_page)
    values = StatisticsPage(user_page).values
    header.open_section("Статистика")
    expect(values).to_have_count(STATISTICS_VALUES)
    numbers = values.all_text_contents()
    header.open_section("Номера")
    expire_login(user_page)

    with expect_unauthorized(user_page):
        header.open_section("Статистика")

    expect_asked_to_log_in(user_page)
    log_in_again(user_page)
    header.open_section("Статистика")
    expect(values).to_have_text(numbers)


# Сам раздел «Отчёты» ничего не запрашивает: об истёкшем входе говорит заказ отчёта.
@pytest.mark.br("§8", "§7")
def test_report_order_asks_to_log_in(user_page):
    header = Header(user_page)
    reports = ReportsPage(user_page)
    expire_login(user_page)
    header.open_section("Отчёты")

    with expect_unauthorized(user_page):
        reports.create_button.click()

    expect_asked_to_log_in(user_page)
    log_in_again(user_page)
    header.open_section("Отчёты")
    expect(reports.create_button).to_be_visible()
    expect(reports.rows).to_have_count(0)


@pytest.mark.br("§2", "§8")
def test_rooms_are_shown_with_expired_login(user_page):
    expire_login(user_page)

    Header(user_page).open_section("Номера")

    # Номера доступны и без входа, поэтому истёкший вход им не мешает.
    expect(RoomsPage(user_page).summary).to_contain_text("Всего номеров: 50.")


# --- Сохранение брони ---


@pytest.mark.br("§8", "BR-11")
def test_new_booking_is_not_saved(bookings_page, new_booking, saved_bookings):
    page = bookings_page.page
    data = new_booking()
    form = bookings_page.open_booking_form()
    form.fill(data)
    expire_login(page)

    with expect_unauthorized(page):
        form.submit()

    expect_asked_to_log_in(page)
    assert saved_bookings() == []

    # Останется ли окно открытым, проверяет следующий тест. Escape закрытому окну не мешает.
    form.press_escape()
    log_in_again(page)
    bookings_page.open_booking_form().create(data)
    expect(bookings_page.row_of(data["email"]).root).to_be_visible()
    assert len(saved_bookings()) == 1


@pytest.mark.br("§8", "BR-08")
@pytest.mark.parametrize("window", ["new", "edit"])
def test_booking_window_is_closed(open_bookings, create_booking, saved_bookings, window):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    page = bookings_page.page
    if window == "new":
        form = bookings_page.open_booking_form()
        form.fill({"name": booking["name"], "email": booking["email"]})
    else:
        form = bookings_page.row_of(booking["id"]).edit()
        expect(form.fields["name"]).to_have_value(booking["name"])
        form.fill({"notes": "Поздний заезд"})
    expire_login(page)

    with expect_unauthorized(page):
        form.submit()

    expect(LoginPage(page).form).to_be_visible()
    assert saved_bookings() == [booking]
    expect(form.window, "Окно брони осталось поверх формы входа").to_be_hidden()
    log_in_again(page)


# --- Действия в строке таблицы ---


@pytest.mark.br("§8", "BR-06", "BR-09")
@pytest.mark.parametrize("action", ["confirm", "cancel", "delete"])
def test_row_action_changes_nothing(
    open_bookings, create_booking, saved_bookings, booking_tag, action
):
    user = ADMIN if action == "delete" else USER  # удаляет только admin (BR-09)
    booking = create_booking(USER)
    bookings_page = open_bookings(user, search=booking_tag)
    page, row = bookings_page.page, bookings_page.row_of(booking["id"])

    def act():
        window = getattr(row, action)()
        if window:  # отмену и удаление нужно подтвердить
            window.accept()

    expect(row.root).to_be_visible()
    expire_login(page)

    with expect_unauthorized(page):
        act()

    expect_asked_to_log_in(page)
    assert saved_bookings() == [booking]

    log_in_again(page, user)
    # Сохранится ли поиск после входа, требования не говорят: задаём его заново.
    bookings_page.reset_filters()
    bookings_page.filter_by({"name": booking_tag})
    act()
    if action == "delete":
        expect(row.root).to_have_count(0)
        assert saved_bookings() == []
    else:
        status = {"confirm": "confirmed", "cancel": "cancelled"}[action]
        expect_status_and_actions(row, status)


# --- Сохранённый вход ---


@pytest.mark.br("§8", "BR-08")
def test_saved_broken_token_opens_login_form(new_context, user_state):
    state = copy.deepcopy(user_state)
    items = [item for origin in state["origins"] for item in origin["localStorage"]]
    saved = [item["value"] for item in items]
    for item in items:
        item["value"] = break_token(item["value"])
    assert [item["value"] for item in items] != saved, "В сохранённом входе не найден токен"
    page = new_context(storage_state=state).new_page()

    with expect_unauthorized(page):
        page.goto("/")

    expect_logged_out(page)
    expect(BookingsPage(page).rows).to_have_count(0)
    log_in_again(page)
