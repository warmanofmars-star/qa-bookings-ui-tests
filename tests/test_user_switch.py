"""BR-08: смена пользователя в одной вкладке, без перезагрузки страницы."""

import re

import pytest
from playwright.sync_api import expect

from checks import money
from config import OTHER_USER, USER
from data.builders import free_slot
from failures import (
    CHANGE_STATUS,
    CREATE_BOOKING,
    EDIT_BOOKING,
    HTTP_500,
    LOAD_BOOKING,
    LOAD_BOOKINGS,
    LOAD_STATISTICS,
    LOG_IN,
    ORDER_REPORT,
    broken,
    hold_first,
    is_sent,
    release,
)
from pages.booking_form import BookingForm
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.notification import ErrorNotification, SuccessNotification
from pages.reports_page import ReportsPage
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


def statistics_in_new_tab(new_context, user):
    """Образец: статистика user во вкладке, где никто другой не входил."""
    clean_login = LoginPage(new_context().new_page())
    clean_login.open()
    log_in(clean_login, user)
    return statistics_texts(clean_login.page)


# Список отчётов проверяет test_reports.py, экран до ответа сервера и поиск — тесты ниже.
@pytest.mark.br("BR-08", "§8")
def test_next_user_does_not_see_data_of_previous_one(create_booking, new_context, login_page):
    # Дорогая бронь: статистика двух пользователей точно разная.
    user_booking = create_booking(USER, "confirmed", free_slot(nights=30, room=50))
    other_booking = create_booking(OTHER_USER)
    other_statistics = statistics_in_new_tab(new_context, OTHER_USER)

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


# --- Поздний успешный ответ на запрос прошлого пользователя ---


def send_and_hold(page, request, act):
    """Отправить запрос через act. Сервер отвечает сразу, а страница ответа ещё не получила."""
    held = hold_first(page, request)
    with page.expect_request(is_sent(request)):
        act()
    [route] = held
    return route, route.fetch()


def switch_to_other_user(page, own_booking):
    """Выйти и войти как OTHER_USER. Его бронь на экране — значит, его данные уже загружены."""
    Header(page).logout()
    log_in(LoginPage(page), OTHER_USER)
    expect(BookingsPage(page).row_of(own_booking["id"]).root).to_be_visible()


def deliver_late(page, route, answer, foreign):
    """Отдать странице старый ответ. foreign — чужие данные, которые в нём должны быть."""
    assert answer.ok, f"Сервер отказал прошлому пользователю: {answer.status}"
    assert foreign in answer.text()
    # Приложение может само отменить старый запрос, тогда опоздавшего ответа не будет.
    if not route.request.failure:
        assert release(page, route, lambda held: held.fulfill(response=answer)).ok


def expect_not_opened(form, booking, message):
    """Окно закрыто. Если нет, сначала смотрим, чья в нём бронь: id в заголовке не из ответа."""
    if form.window.is_visible():
        expect(form.fields["name"], message).not_to_have_value(booking["name"])
    expect(form.window).to_be_hidden()


@pytest.mark.br("BR-08", "BR-10", "§8")
def test_late_statistics_do_not_replace_new_ones(create_booking, new_context, login_page):
    # Дорогая бронь: статистика двух пользователей точно разная.
    create_booking(USER, "confirmed", free_slot(nights=30, room=50))
    other_booking = create_booking(OTHER_USER)
    own = statistics_in_new_tab(new_context, OTHER_USER)
    page = login_page.page
    statistics = StatisticsPage(page)
    log_in(login_page, USER)
    previous = statistics_texts(page)
    assert previous != own
    route, answer = send_and_hold(page, LOAD_STATISTICS, statistics.refresh)
    revenue = answer.json()["totalRevenue"]
    assert money(revenue) in previous
    switch_to_other_user(page, other_booking)
    Header(page).open_section("Статистика")
    expect(statistics.values).to_have_text(own)

    deliver_late(page, route, answer, str(revenue))

    expect(
        statistics.values, "Поздний ответ показал статистику предыдущего пользователя"
    ).not_to_have_text(previous)
    expect(statistics.values).to_have_text(own)


@pytest.mark.br("BR-08", "§8")
def test_late_booking_does_not_open_for_next_user(create_booking, booking_tag, login_page):
    booking = create_booking(USER, name=f"Previous {booking_tag}")
    other_booking = create_booking(OTHER_USER)
    page = login_page.page
    log_in(login_page, USER)
    row = BookingsPage(page).row_of(booking["id"])
    route, answer = send_and_hold(page, LOAD_BOOKING, row.edit)
    switch_to_other_user(page, other_booking)
    form = BookingForm(page, title="Изменение бронирования")
    expect(form.window).to_be_hidden()

    deliver_late(page, route, answer, booking["name"])

    expect_not_opened(form, booking, "Поздний ответ открыл бронь предыдущего пользователя")


# Отличие от ui#16: там окно было открыто до выхода, а здесь оно открывается после.
@pytest.mark.br("BR-08", "§8")
def test_late_booking_does_not_open_over_login_form(create_booking, booking_tag, login_page):
    booking = create_booking(USER, name=f"Previous {booking_tag}")
    page = login_page.page
    log_in(login_page, USER)
    row = BookingsPage(page).row_of(booking["id"])
    route, answer = send_and_hold(page, LOAD_BOOKING, row.edit)
    Header(page).logout()
    expect(login_page.form).to_be_visible()
    form = BookingForm(page, title="Изменение бронирования")
    expect(form.window).to_be_hidden()

    deliver_late(page, route, answer, booking["name"])

    expect(login_page.form).to_be_visible()
    expect_not_opened(form, booking, "Поздний ответ открыл бронь поверх формы входа")


@pytest.mark.br("BR-08", "§8")
@pytest.mark.parametrize(
    "request_", [CREATE_BOOKING, EDIT_BOOKING, CHANGE_STATUS], ids=["create", "edit", "confirm"]
)
def test_late_success_does_not_name_previous_guest(
    create_booking, new_booking, booking_tag, login_page, request_
):
    guest = f"Previous {booking_tag}"
    other_booking = create_booking(OTHER_USER)
    page = login_page.page
    bookings_page = BookingsPage(page)
    if request_ != CREATE_BOOKING:
        row = bookings_page.row_of(create_booking(USER, name=guest)["id"])
    log_in(login_page, USER)
    if request_ == CHANGE_STATUS:
        act = row.confirm
    else:
        if request_ == CREATE_BOOKING:
            form = bookings_page.open_booking_form()
            form.fill(new_booking(name=guest))
        else:
            form = row.edit()
            expect(form.fields["name"]).to_have_value(guest)
        act = form.submit
    route, answer = send_and_hold(page, request_, act)
    if request_ != CHANGE_STATUS:
        form.press_escape()  # пока окно открыто, кнопка «Выйти» недоступна
        expect(form.window).to_be_hidden()
    switch_to_other_user(page, other_booking)

    deliver_late(page, route, answer, guest)

    # Без повторов: уведомление само исчезает примерно через 5 секунд.
    shown = " | ".join(SuccessNotification(page).text.all_inner_texts())
    assert guest not in shown, f"Уведомление назвало гостя предыдущего пользователя: {shown}"


# Отличие от ui#11: до позднего ответа список пуст, чужой отчёт появляется уже при новом входе.
@pytest.mark.br("BR-08", "§7", "§8")
def test_late_report_is_not_added_for_next_user(create_booking, login_page):
    other_booking = create_booking(OTHER_USER)
    page = login_page.page
    reports = ReportsPage(page)
    log_in(login_page, USER)
    expect(BookingsPage(page).counter).to_contain_text("Показано")
    Header(page).open_section("Отчёты")
    route, answer = send_and_hold(page, ORDER_REPORT, reports.create_button.click)
    report_id = answer.json()["id"]
    switch_to_other_user(page, other_booking)
    Header(page).open_section("Отчёты")
    expect(reports.create_button).to_be_visible()
    expect(reports.rows).to_have_count(0)

    deliver_late(page, route, answer, report_id)

    expect(
        reports.rows.filter(has_text=report_id),
        "Поздний ответ добавил отчёт предыдущего пользователя",
    ).to_have_count(0)


@pytest.mark.br("BR-08", "§8")
def test_late_login_does_not_replace_newer_one(create_booking, login_page):
    other_booking = create_booking(OTHER_USER)
    page = login_page.page
    user_name = Header(page).user_name
    route, answer = send_and_hold(
        page, LOG_IN, lambda: login_page.login(USER["email"], USER["password"])
    )
    if login_page.submit_button.is_disabled():
        return  # второй вход до ответа невозможен — это тоже правильно
    log_in(login_page, OTHER_USER)
    expect(BookingsPage(page).row_of(other_booking["id"]).root).to_be_visible()

    deliver_late(page, route, answer, USER["email"])

    expect(user_name, "Поздний ответ на вход сменил пользователя").to_have_text(OTHER_USER["name"])
    expect(BookingsPage(page).row_of(other_booking["id"]).root).to_be_visible()
