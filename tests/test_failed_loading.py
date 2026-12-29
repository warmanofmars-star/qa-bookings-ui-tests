"""Сбой при чтении данных: ошибка видна, она не похожа на «данных нет», повтор помогает.

Смена пользователя, гонка ответов и отчёты — в test_user_switch.py, test_rooms.py
и test_reports.py, рядом с похожими тестами.
"""

import re

import pytest
from playwright.sync_api import expect

from checks import expect_clear_error
from config import USER
from data.builders import free_slot
from data.rooms import ALL_ROOMS, SUITE
from failures import (
    CHECK_LOGIN,
    ERROR_OR_NO_NETWORK,
    HTML_TEXT,
    HTTP_500,
    HTTP_503,
    LOAD_BOOKINGS,
    LOAD_INFO,
    LOAD_ROOMS,
    LOAD_STATISTICS,
    SEARCH_ROOMS,
    broken,
    connection_lost,
    html_502,
    no_answer,
)
from pages.booking_form import BookingForm
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.notification import ErrorNotification
from pages.rooms_page import RoomsPage
from pages.statistics_page import StatisticsPage

pytestmark = pytest.mark.br("BR-11")

STATISTICS_VALUES = 8  # всего, три статуса, выручка, три категории


@pytest.fixture
def saved_login_page(booking_tag, new_context, user_state):
    """Пустая вкладка с сохранённым входом USER: приложение откроет сам тест."""
    return new_context(storage_state=user_state).new_page()


def expect_loading_failed(page):
    """Ошибка видна, и загрузка не продолжается без конца."""
    expect_clear_error(ErrorNotification(page).root)
    expect(page.get_by_text("Загрузка").filter(visible=True)).to_have_count(0)


# --- Разделы ---


@pytest.mark.br("§6")
@pytest.mark.parametrize(
    "failure", [HTTP_500, HTTP_503, connection_lost], ids=["500", "503", "no_network"]
)
def test_bookings_table(open_bookings, create_booking, failure):
    old = create_booking(USER)
    bookings_page = open_bookings(USER)
    page = bookings_page.page
    expect(bookings_page.row_of(old["id"]).root).to_be_visible()
    new = create_booking(USER)

    with broken(page, LOAD_BOOKINGS, failure):
        bookings_page.refresh()
        expect_loading_failed(page)
    expect(bookings_page.empty_message).to_have_count(0)

    bookings_page.refresh()

    # Новая бронь видна только в свежем ответе сервера.
    expect(bookings_page.row_of(new["id"]).root).to_be_visible()
    expect(bookings_page.row_of(old["id"]).root).to_be_visible()


@pytest.mark.br("BR-10")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_statistics(create_booking, user_page, failure):
    create_booking(USER)  # числа точно не нулевые
    statistics = StatisticsPage(user_page)

    with broken(user_page, LOAD_STATISTICS, failure):
        Header(user_page).open_section("Статистика")
        expect_loading_failed(user_page)
    expect(statistics.values).to_have_count(0)  # в том числе нет нулей

    with user_page.expect_response("**/api/statistics") as answer:
        statistics.refresh()

    expect(statistics.values).to_have_count(STATISTICS_VALUES)
    expect(statistics.values.first).to_have_text(str(answer.value.json()["total"]))


@pytest.mark.br("§3")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_list_of_rooms(user_page, failure):
    header = Header(user_page)
    rooms_page = RoomsPage(user_page)
    # Таблица загружена — значит, приложение закончило свои первые запросы.
    expect(BookingsPage(user_page).counter).to_contain_text("Показано")

    with broken(user_page, LOAD_ROOMS, failure):
        header.open_section("Номера")
        expect_loading_failed(user_page)
    expect(rooms_page.empty_message).to_have_count(0)

    header.open_section("Отчёты")
    header.open_section("Номера")

    expect(rooms_page.cards).to_have_count(len(ALL_ROOMS))


@pytest.mark.br("§3")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_search_for_rooms(user_page, failure):
    slot = free_slot()
    Header(user_page).open_section("Номера")
    rooms_page = RoomsPage(user_page)
    expect(rooms_page.cards).to_have_count(len(ALL_ROOMS))

    with broken(user_page, SEARCH_ROOMS, failure):
        rooms_page.search(
            {"checkIn": slot["checkIn"], "checkOut": slot["checkOut"], "category": SUITE.name}
        )
        expect_loading_failed(user_page)
    expect(rooms_page.empty_message).to_have_count(0)
    expect(rooms_page.summary).not_to_contain_text("Свободно")

    rooms_page.search({})  # поля не меняем: повтор того же поиска

    expect(rooms_page.numbers).to_have_text([f"№{room}" for room in SUITE.rooms])


@pytest.mark.br("§6")
def test_html_instead_of_bookings(open_bookings, create_booking):
    bookings_page = open_bookings(USER)
    page = bookings_page.page
    expect(bookings_page.counter).to_contain_text("Показано")
    booking = create_booking(USER)

    with broken(page, LOAD_BOOKINGS, html_502):
        bookings_page.refresh()
        expect_loading_failed(page)
    expect(page.get_by_role("heading", name=HTML_TEXT)).to_have_count(0)
    expect(bookings_page.empty_message).to_have_count(0)

    bookings_page.refresh()

    expect(bookings_page.row_of(booking["id"]).root).to_be_visible()


# Сообщение не проверяется: сколько ждать ответа, требования не говорят.
@pytest.mark.parametrize(
    "section,request_",
    [("Бронирования", LOAD_BOOKINGS), ("Статистика", LOAD_STATISTICS)],
    ids=["bookings", "statistics"],
)
def test_unanswered_request_does_not_block_app(user_page, create_booking, section, request_):
    header = Header(user_page)
    rooms_page = RoomsPage(user_page)
    expect(BookingsPage(user_page).counter).to_contain_text("Показано")
    header.open_section("Отчёты")
    booking = create_booking(USER)

    with broken(user_page, request_, no_answer):
        with user_page.expect_request(lambda sent: request_.has_path(sent.url)):
            header.open_section(section)
        header.open_section("Номера")
        expect(rooms_page.cards).to_have_count(len(ALL_ROOMS))

    header.open_section(section)

    if section == "Бронирования":
        expect(BookingsPage(user_page).row_of(booking["id"]).root).to_be_visible()
    else:
        expect(StatisticsPage(user_page).values).to_have_count(STATISTICS_VALUES)


# --- Открытие приложения с сохранённым входом ---


@pytest.mark.br("§8")
@pytest.mark.parametrize(
    "failure,event",
    [
        (HTTP_500, "requestfinished"),
        (connection_lost, "requestfailed"),
        (no_answer, "request"),  # запрос отправлен, больше ждать нечего
    ],
    ids=["500", "no_network", "no_answer"],
)
def test_saved_login_is_kept_after_failed_check(saved_login_page, failure, event):
    page = saved_login_page

    # Что в это время на экране, тест не проверяет: docs/COVERAGE.md, вопрос 45.
    with broken(page, CHECK_LOGIN, failure):
        with page.expect_event(event, lambda request: CHECK_LOGIN.has_path(request.url)):
            page.goto("/")
        # Два кадра: приложение успело бы забыть вход из-за сбоя.
        page.evaluate(
            "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
        )

    page.goto("/")

    expect(Header(page).user_name).to_have_text(USER["name"])
    expect(BookingsPage(page).counter).to_contain_text("Показано")


@pytest.mark.br("§8")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_failed_check_of_saved_login_shows_error(saved_login_page, failure):
    page = saved_login_page
    login_page = LoginPage(page)

    with broken(page, CHECK_LOGIN, failure):
        page.goto("/")
        expect(login_page.form.or_(Header(page).user_name).filter(visible=True)).to_have_count(1)
        # Блок ошибки в форме есть всегда, поэтому ищем в нём текст.
        errors = ErrorNotification(page).root.or_(login_page.error)
        expect(
            errors.filter(has_text=re.compile(r"\S")),
            "Вход не проверен из-за сбоя, а сообщения об этом нет",
        ).to_have_count(1)


# Таблице при открытии нужны два запроса: сами брони и список номеров.
@pytest.mark.br("§6")
@pytest.mark.parametrize("request_", [LOAD_BOOKINGS, LOAD_ROOMS], ids=["bookings", "rooms"])
def test_table_fails_when_app_opens(saved_login_page, create_booking, request_):
    page = saved_login_page
    bookings_page = BookingsPage(page)
    booking = create_booking(USER)

    with broken(page, request_, HTTP_500):
        page.goto("/")
        expect_loading_failed(page)
    expect(Header(page).user_name).to_have_text(USER["name"])
    expect(bookings_page.empty_message).to_have_count(0)

    bookings_page.refresh()

    expect(bookings_page.row_of(booking["id"]).root).to_be_visible()


@pytest.mark.br("§2")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_new_booking_opens_after_failed_info(saved_login_page, failure):
    page = saved_login_page
    bookings_page = BookingsPage(page)
    with broken(page, LOAD_INFO, failure):
        page.goto("/")
        expect(bookings_page.counter).to_contain_text("Показано")

    # Сервер снова отвечает, страницу не перезагружаем.
    form = bookings_page.open_booking_form()

    expect(form.window, "Сервер отвечает, а окно новой брони не открывается").to_be_visible()


@pytest.mark.br("§2")
def test_new_booking_without_rooms_shows_error(saved_login_page):
    page = saved_login_page
    bookings_page = BookingsPage(page)
    error = ErrorNotification(page)

    with broken(page, LOAD_ROOMS, HTTP_500):
        page.goto("/")
        # Это ошибка таблицы. Закрываем её, чтобы увидеть ответ на нажатие кнопки.
        error.close()
        expect(error.root).to_have_count(0)
        with page.expect_request("**/api/rooms"):
            bookings_page.open_booking_form()
        expect(
            BookingForm(page).window.or_(error.root).filter(visible=True),
            "Кнопка «Новое бронирование» не открыла окно и не показала ошибку",
        ).to_have_count(1)
