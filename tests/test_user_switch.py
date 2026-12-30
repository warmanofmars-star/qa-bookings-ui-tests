"""BR-08: смена пользователя в одной вкладке, без перезагрузки страницы."""

import re

import pytest
from playwright.sync_api import expect

from config import OTHER_USER, USER
from data.builders import free_slot
from failures import HTTP_500, LOAD_BOOKING, LOAD_BOOKINGS, LOAD_STATISTICS, broken
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.notification import ErrorNotification
from pages.statistics_page import StatisticsPage

STATISTICS_VALUES = 8  # всего, три статуса, выручка, три категории


def log_in(login_page, user):
    login_page.login(user["email"], user["password"])
    expect(Header(login_page.page).user_name).to_have_text(user["name"])


def statistics_texts(page):
    """Открыть «Статистику» впервые в этой вкладке и прочитать все числа."""
    # Таблица загружена: иначе её запрос мог бы уйти уже после выхода, без токена.
    expect(BookingsPage(page).counter).to_contain_text("Показано")
    Header(page).open_section("Статистика")
    values = StatisticsPage(page).values
    expect(values).to_have_count(STATISTICS_VALUES)
    return values.all_text_contents()


# Список отчётов проверяет test_reports.py, экран до ответа сервера и поиск — тесты ниже.
@pytest.mark.br("BR-08", "§8")
def test_next_user_does_not_see_data_of_previous_one(create_booking, new_context, login_page):
    # Дорогая бронь: статистика двух пользователей точно разная.
    user_booking = create_booking(USER, "confirmed", free_slot(nights=30, room=50))
    other_booking = create_booking(OTHER_USER)
    # Образец: статистика OTHER_USER во вкладке, где USER не входил.
    clean_login = LoginPage(new_context().new_page())
    clean_login.open()
    log_in(clean_login, OTHER_USER)
    other_statistics = statistics_texts(clean_login.page)

    page = login_page.page
    header = Header(page)
    bookings_page = BookingsPage(page)
    log_in(login_page, USER)
    expect(bookings_page.row_of(user_booking["id"]).root).to_be_visible()
    form = bookings_page.open_booking_form()
    form.fill({"name": user_booking["name"], "email": user_booking["email"]})
    form.cancel()
    assert statistics_texts(page) != other_statistics

    header.logout()
    log_in(login_page, OTHER_USER)

    # Своя бронь на экране — значит, список уже загружен для нового пользователя.
    expect(bookings_page.row_of(other_booking["id"]).root).to_be_visible()
    expect(bookings_page.row_of(user_booking["id"]).root).to_have_count(0)
    form = bookings_page.open_booking_form()
    expect(form.fields["name"]).to_have_value(OTHER_USER["name"])
    expect(form.fields["email"]).to_have_value(OTHER_USER["email"])
    form.cancel()
    header.open_section("Статистика")
    expect(StatisticsPage(page).values).to_have_text(other_statistics)


def never_answer(route):
    """Обработчик page.route: запрос отправлен, а ответа всё нет."""


@pytest.mark.br("BR-08", "§8")
def test_previous_bookings_are_not_shown_before_response(create_booking, login_page):
    booking = create_booking(USER)
    page = login_page.page
    row = BookingsPage(page).row_of(booking["id"])
    log_in(login_page, USER)
    expect(row.root).to_be_visible()
    Header(page).logout()
    bookings_request = re.compile(r"/api/bookings\?")
    page.route(bookings_request, never_answer)

    with page.expect_request(bookings_request):
        log_in(login_page, OTHER_USER)

    expect(row.root, "До ответа сервера видна бронь предыдущего пользователя").to_be_hidden()


# Строка предыдущего пользователя остаётся на экране из-за ui#11, и кнопку в ней можно нажать.
@pytest.mark.br("BR-08", "§8")
def test_edit_in_previous_row_does_not_open_booking(create_booking, login_page):
    booking = create_booking(USER)
    page = login_page.page
    row = BookingsPage(page).row_of(booking["id"])
    log_in(login_page, USER)
    expect(row.root).to_be_visible()
    Header(page).logout()
    bookings_request = re.compile(r"/api/bookings\?")
    page.route(bookings_request, never_answer)
    with page.expect_request(bookings_request):
        log_in(login_page, OTHER_USER)
    if not row.edit_button.is_visible():
        pytest.skip("Строки предыдущего пользователя на экране нет: нажимать нечего")

    with page.expect_response(LOAD_BOOKING.is_answered_by):
        form = row.edit()

    # Ответ уже показан: открылось окно или появилась ошибка.
    expect(form.window.or_(ErrorNotification(page).root)).to_be_visible()
    expect(form.fields["name"], "В окне видна бронь предыдущего пользователя").not_to_have_value(
        booking["name"]
    )
    expect(form.window).to_be_hidden()


@pytest.mark.br("BR-08", "BR-10", "§8")
def test_previous_statistics_are_not_shown_before_response(create_booking, login_page):
    create_booking(USER)  # числа точно не нулевые
    page = login_page.page
    header = Header(page)
    log_in(login_page, USER)
    previous = statistics_texts(page)
    header.logout()
    statistics_request = "**/api/statistics"
    page.route(statistics_request, never_answer)
    log_in(login_page, OTHER_USER)

    with page.expect_request(statistics_request):
        header.open_section("Статистика")

    statistics = StatisticsPage(page)
    expect(statistics.refresh_button).to_be_visible()
    expect(
        statistics.values, "До ответа сервера видна статистика предыдущего пользователя"
    ).not_to_have_text(previous)


@pytest.mark.br("BR-08", "BR-10", "BR-11", "§8")
def test_previous_statistics_are_not_shown_after_error(create_booking, login_page):
    create_booking(USER)  # числа точно не нулевые
    page = login_page.page
    header = Header(page)
    log_in(login_page, USER)
    previous = statistics_texts(page)
    header.logout()
    log_in(login_page, OTHER_USER)

    with broken(page, LOAD_STATISTICS, HTTP_500):
        header.open_section("Статистика")
        expect(ErrorNotification(page).root).to_be_visible()

    expect(
        StatisticsPage(page).values, "После ошибки видна статистика предыдущего пользователя"
    ).not_to_have_text(previous)


@pytest.mark.br("BR-08", "BR-11", "§8")
def test_previous_counter_is_not_shown_after_error(create_booking, login_page):
    booking = create_booking(USER)
    page = login_page.page
    bookings_page = BookingsPage(page)
    log_in(login_page, USER)
    expect(bookings_page.row_of(booking["id"]).root).to_be_visible()
    previous = bookings_page.counter.inner_text()
    Header(page).logout()

    with broken(page, LOAD_BOOKINGS, HTTP_500):
        log_in(login_page, OTHER_USER)
        expect(ErrorNotification(page).root).to_be_visible()

    expect(bookings_page.row_of(booking["id"]).root).to_have_count(0)
    expect(
        bookings_page.counter, "После ошибки видно число броней предыдущего пользователя"
    ).not_to_have_text(previous)


@pytest.mark.br("BR-08", "§8")
def test_guest_name_in_search_is_cleared(booking_tag, login_page):
    bookings_page = BookingsPage(login_page.page)
    log_in(login_page, USER)
    bookings_page.filter_by({"name": f"Guest {booking_tag}"})
    Header(login_page.page).logout()

    log_in(login_page, OTHER_USER)

    expect(
        bookings_page.filters["name"], "В поиске осталось имя гостя предыдущего пользователя"
    ).to_have_value("")
