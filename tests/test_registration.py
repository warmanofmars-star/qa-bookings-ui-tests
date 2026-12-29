"""Регистрация: форма, границы полей, занятый e-mail, двойной клик.

После регистрации приложение просит войти: в требованиях этого шага нет, см. docs/COVERAGE.md.
"""

import pytest
from playwright.sync_api import expect

from api.bookings_api import can_log_in, register_if_missing
from checks import expect_row
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.notification import SuccessNotification

REGISTER_REQUEST = "**/api/auth/register"


@pytest.fixture
def registration_page(new_user, login_page):
    """Открытая форма регистрации. new_user стоит первым: уборка идёт после закрытия страницы."""
    return login_page.open_registration()


def expect_registered(page):
    """Регистрация прошла: есть уведомление, и открыта форма входа."""
    expect(SuccessNotification(page).title).to_have_text("Регистрация успешна")
    expect(LoginPage(page).form).to_be_visible()


def log_in(page, user):
    LoginPage(page).login(user["email"], user["password"])
    expect(Header(page).user_name).to_have_text(user["name"])


@pytest.mark.br("§2")
def test_login_and_registration_forms_switch(login_page):
    registration_page = login_page.open_registration()
    expect(registration_page.form).to_be_visible()
    expect(login_page.form).to_be_hidden()

    registration_page.open_login()

    expect(login_page.form).to_be_visible()
    expect(registration_page.form).to_be_hidden()


@pytest.mark.br("§2", "§8", "BR-08")
def test_new_user_registers_and_creates_booking(registration_page, new_user, new_booking):
    page = registration_page.page
    header = Header(page)
    bookings_page = BookingsPage(page)
    user = new_user()

    registration_page.register(user)

    expect_registered(page)
    log_in(page, user)
    expect(header.user_role).to_have_text(f"user · {user['email']}")
    expect(bookings_page.empty_message).to_have_text("Бронирований не найдено")
    expect(bookings_page.counter).to_have_text("Показано 0–0 из 0")

    booking = new_booking()
    bookings_page.open_booking_form().create(booking)
    expect_row(bookings_page.row_of(booking["email"]), {**booking, "status": "pending"})

    header.logout()
    log_in(page, user)
    expect(bookings_page.row_of(booking["email"]).root).to_be_visible()


@pytest.mark.br("§2", "§8")
@pytest.mark.parametrize(
    "changes",
    [{"name": "Ab"}, {"name": "N" * 100}, {"password": "Secret1!"}, {"password": "p" * 64}],
    ids=["name_2", "name_100", "password_8", "password_64"],
)
def test_boundary_values_are_accepted(registration_page, new_user, changes):
    user = new_user(**changes)

    registration_page.register(user)

    expect_registered(registration_page.page)
    log_in(registration_page.page, user)


WRONG_VALUES = {
    "name_0": ("name", ""),
    "name_1": ("name", "A"),
    "name_101": ("name", "N" * 101),
    "password_0": ("password", ""),
    "password_7": ("password", "Secret1"),
    "password_65": ("password", "p" * 65),
    "email_empty": ("email", ""),
    "email_with_space": ("email", None),  # значение с меткой теста собирается в тесте
}


@pytest.mark.br("BR-11", "§8")
@pytest.mark.parametrize("field,value", WRONG_VALUES.values(), ids=WRONG_VALUES)
def test_wrong_value_is_rejected_and_can_be_fixed(
    registration_page, new_user, base_url, field, value
):
    page = registration_page.page
    user = new_user()
    if value is None:
        value = f"guest {user['email']}"
    wrong_user = new_user(**{**user, field: value})

    registration_page.register(wrong_user)

    expect(registration_page.error).to_contain_text("Request validation failed")
    # Названо нужное поле, и только оно.
    expect(registration_page.error).to_contain_text(f"• {field}:")
    for other in registration_page.fields.keys() - {field}:
        expect(registration_page.error).not_to_contain_text(f"• {other}:")
    # Полное значение на месте: лишний символ не обрезан, его отклонил сервер.
    expect(registration_page.fields["name"]).to_have_value(wrong_user["name"])
    expect(registration_page.fields["email"]).to_have_value(wrong_user["email"])
    expect(registration_page.form).to_be_visible()
    expect(Header(page).user_block).to_be_hidden()
    assert not can_log_in(base_url, wrong_user)

    # Тот же e-mail не занят — значит, при отказе пользователь не создан.
    registration_page.register({field: user[field], "password": user["password"]})

    expect_registered(page)
    assert can_log_in(base_url, user)


@pytest.mark.br("BR-11", "§8")
def test_taken_email_is_rejected(registration_page, new_user, base_url):
    page = registration_page.page
    # Свой пользователь, а не USER: дефект не должен испортить общий пароль.
    owner = new_user(name="First Owner", password="First123!")
    register_if_missing(base_url, owner)
    stranger = {**owner, "name": "Second Owner", "password": "Second123!"}

    registration_page.register(stranger)

    expect(registration_page.error).to_contain_text(f"{owner['email']} already exists")
    expect(registration_page.error).to_contain_text("• email:")
    expect(registration_page.fields["name"]).to_have_value(stranger["name"])
    expect(registration_page.fields["email"]).to_have_value(stranger["email"])
    expect(Header(page).user_block).to_be_hidden()
    assert not can_log_in(base_url, stranger)
    registration_page.open_login()
    log_in(page, owner)


# Главная проверка — один запрос: лишний форма отправляет каждый раз. Второй пользователь
# появляется не всегда, это гонка на сервере:
# https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/35
# Пользователей считаем в базе: через API двух одинаковых не увидеть.
@pytest.mark.br("§8")
@pytest.mark.parametrize("slow", [False, True], ids=["usual", "slow"])
def test_double_click_creates_one_user(registration_page, new_user, users_db, slow):
    page = registration_page.page
    user = new_user()
    registration_page.fill(user)
    requests, held = [], []

    def remember(request):
        if request.url.endswith("/api/auth/register"):
            requests.append(request)

    def hold_until_clicked(route):
        """Замедление: ответа нет, пока не сделаны оба клика."""
        if slow:
            held.append(route)
        else:
            route.continue_()

    page.on("request", remember)
    page.route(REGISTER_REQUEST, hold_until_clicked)
    with page.expect_response(REGISTER_REQUEST):
        with page.expect_request(REGISTER_REQUEST):
            registration_page.submit_button.dblclick()
        slow = False
        for route in held:
            route.continue_()
    for request in requests:
        request.response()  # дождаться ответа на каждый запрос, и на лишний тоже

    sent = len(requests)
    assert sent == 1, f"Двойной клик отправил запросов на регистрацию: {sent}"
    expect(LoginPage(page).form).to_be_visible()
    count = users_db.count(user["email"])
    assert count == 1, f"Двойной клик создал пользователей: {count}"
    expect(SuccessNotification(page).root).to_have_count(1)


@pytest.mark.br("§8")
def test_second_click_while_waiting_creates_one_user(registration_page, new_user, users_db):
    page = registration_page.page
    user = new_user()
    registration_page.fill(user)
    answers = []

    def click_again_before_answer(route):
        """Сервер уже создал пользователя, но ответ до страницы ещё не дошёл."""
        response = route.fetch()
        answers.append(response)
        if len(answers) == 1:
            # force: приложение вправе заблокировать кнопку, обычный клик ждал бы её.
            registration_page.submit_button.click(force=True)
        route.fulfill(response=response)

    page.route(REGISTER_REQUEST, click_again_before_answer)

    registration_page.submit()

    expect_registered(page)
    # Дождаться ответа и на второй запрос: он мог создать ещё одного пользователя,
    # а незаконченный запрос после теста сорвал бы следующий.
    page.unroute_all(behavior="wait")
    assert users_db.count(user["email"]) == 1


@pytest.mark.br("§8")
def test_password_is_hidden(login_page):
    registration_page = login_page.open_registration()
    registration_page.fill({"password": "Secret123!"})
    expect(registration_page.fields["password"]).to_have_attribute("type", "password")

    registration_page.open_login()
    login_page.password.fill("Secret123!")
    expect(login_page.password).to_have_attribute("type", "password")


@pytest.mark.br("§2")
def test_html_in_name_is_shown_as_text(registration_page, new_user):
    page = registration_page.page
    user = new_user(name="<b>Bold</b> <img src=x>")
    registration_page.register(user)
    expect_registered(page)

    log_in(page, user)  # здесь имя сравнивается целиком, вместе с тегами

    expect(Header(page).user_name.locator("*")).to_have_count(0)
