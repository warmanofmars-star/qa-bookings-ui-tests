"""Истёкший вход (§8): сервер сам отвечает 401, в том числе с опозданием, после нового входа.

Просроченный и неверный токен по §8 дают одинаковый ответ, поэтому ждать час не нужно.
Токен портится только в запросах своей страницы, общий вход остаётся рабочим.
"""

import copy
import re

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from checks import expect_logged_out, expect_status_and_actions
from config import ADMIN, OTHER_USER, USER
from failures import LOAD_BOOKINGS, LOAD_ROOMS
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


def send_with_broken_token(route):
    """Отправить запрос на настоящий сервер с испорченным токеном."""
    headers = route.request.headers
    if "authorization" in headers:
        headers = {**headers, "authorization": break_token(headers["authorization"])}
    route.continue_(headers=headers)


def expire_login(page):
    """С этого момента запросы страницы уходят на настоящий сервер с испорченным токеном."""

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
    # После входа приложение само загружает таблицу: ответ 200 значит, что новый токен рабочий.
    # По экрану этого не видно: до ответа на нём остаются старые строки (ui#11).
    with page.expect_response(lambda answer: LOAD_BOOKINGS.is_answered_by(answer) and answer.ok):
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


# --- Поздний ответ на запрос прошлого входа ---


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


def release(page, route, send):
    """Отпустить запрос через send(route), дождаться, пока ответ дойдёт, и вернуть его."""
    with page.expect_event("requestfinished", lambda request: request == route.request):
        send(route)
    # Два кадра: приложение успело бы отреагировать на ответ.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    return route.request.response()


def expect_still_logged_in(page, user, booking):
    """Новый вход работает: пользователь в приложении, и сервер отдаёт ему его брони."""
    bookings_page = BookingsPage(page)
    expect(
        LoginPage(page).form, "Поздний ответ на запрос прошлого входа закрыл новый вход"
    ).to_be_hidden()
    expect(Header(page).user_name).to_have_text(user["name"])
    with page.expect_response(LOAD_BOOKINGS.is_answered_by) as answer:
        bookings_page.refresh()
    assert answer.value.ok, f"Новый вход не работает: {answer.value.status}"
    expect(bookings_page.row_of(booking["id"]).root).to_be_visible()


@pytest.mark.br("§8")
def test_late_401_does_not_close_new_login(open_bookings, create_booking):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    page = bookings_page.page
    expire_login(page)
    held = hold_first(page, LOAD_BOOKINGS)
    with page.expect_request(is_sent(LOAD_BOOKINGS)):
        bookings_page.refresh()
    # Об истёкшем входе приложение узнаёт из ответа на другой запрос.
    with expect_unauthorized(page):
        Header(page).open_section("Статистика")
    expect_asked_to_log_in(page)
    log_in_again(page)
    expect(bookings_page.row_of(booking["id"]).root).to_be_visible()

    [old_request] = held
    # Приложение может само отменить старый запрос, тогда опоздавшего ответа не будет.
    if not old_request.request.failure:
        assert release(page, old_request, send_with_broken_token).status == 401

    expect_still_logged_in(page, USER, booking)


next_users = pytest.mark.parametrize(
    "next_user", [USER, OTHER_USER], ids=["same_user", "other_user"]
)


# Токен здесь никто не портит: выход случился между двумя запросами одной загрузки таблицы.
@pytest.mark.br("§8")
@next_users
def test_late_401_after_logout_does_not_close_new_login(create_booking, login_page, next_user):
    booking = create_booking(next_user)
    page, header = login_page.page, Header(login_page.page)
    rooms = hold_first(page, LOAD_ROOMS)
    with page.expect_request(is_sent(LOAD_ROOMS)):
        login_page.login(USER["email"], USER["password"])
    expect(header.user_name).to_have_text(USER["name"])
    header.logout()
    expect(login_page.form).to_be_visible()

    held = hold_first(page, LOAD_BOOKINGS)
    try:
        # Получив номера, приложение запрашивает брони, хотя вход уже закрыт.
        with page.expect_request(is_sent(LOAD_BOOKINGS), timeout=5_000):
            rooms[0].continue_()
    except PlaywrightTimeoutError:
        pass  # после выхода приложение ничего не запрашивает — это тоже правильно
    log_in_again(page, next_user)
    expect(BookingsPage(page).row_of(booking["id"]).root).to_be_visible()
    for old_request in held:
        if not old_request.request.failure:
            assert release(page, old_request, lambda route: route.continue_()).status == 401

    expect_still_logged_in(page, next_user, booking)


# Запрос ушёл до выхода, с рабочим токеном: сервер отвечает 200 и отдаёт список прошлого входа.
@pytest.mark.br("BR-08", "§8")
@next_users
def test_late_bookings_after_logout_do_not_replace_new_ones(create_booking, login_page, next_user):
    page = login_page.page
    bookings_page = BookingsPage(page)
    login_page.login(USER["email"], USER["password"])
    expect(bookings_page.counter).to_contain_text("Показано")
    held = hold_first(page, LOAD_BOOKINGS)
    with page.expect_request(is_sent(LOAD_BOOKINGS)):
        bookings_page.refresh()
    [old_request] = held
    old_answer = old_request.fetch()  # сервер ответил сразу, до страницы ответ дойдёт позже
    Header(page).logout()
    booking = create_booking(next_user)  # в старом ответе её нет
    row = bookings_page.row_of(booking["id"])
    log_in_again(page, next_user)
    expect(row.root).to_be_visible()

    if not old_request.request.failure:
        late = release(page, old_request, lambda route: route.fulfill(response=old_answer))
        assert late.ok
        assert booking["id"] not in late.text()

    expect(row.root, "Старый список заменил новый").to_be_visible()
    expect_still_logged_in(page, next_user, booking)
