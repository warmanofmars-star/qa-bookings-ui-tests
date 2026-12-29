"""Сбой при изменении данных: нет ложного успеха, введённое на месте, повтор сохраняет один раз."""

import pytest
from playwright.sync_api import expect

from api.bookings_api import can_log_in
from checks import expect_clear_error, expect_row, expect_status_and_actions
from config import ADMIN, USER
from failures import (
    CHANGE_STATUS,
    CREATE_BOOKING,
    DELETE_BOOKING,
    EDIT_BOOKING,
    ERROR_OR_NO_NETWORK,
    HTML_TEXT,
    HTTP_500,
    LOG_IN,
    REGISTER,
    answer_lost,
    broken,
    html_502,
)
from pages.header import Header
from pages.notification import ErrorNotification, SuccessNotification

pytestmark = pytest.mark.br("BR-11")


# --- Вход и регистрация ---


@pytest.mark.br("§8")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_login(login_page, failure):
    header = Header(login_page.page)

    with broken(login_page.page, LOG_IN, failure):
        login_page.login(USER["email"], USER["password"])
        expect_clear_error(login_page.error)
    expect(login_page.email).to_have_value(USER["email"])
    expect(header.user_block).to_be_hidden()

    # Останется ли пароль, требования не говорят, а e-mail заново не вводим.
    login_page.password.fill(USER["password"])
    login_page.submit_button.click()

    expect(header.user_name).to_have_text(USER["name"])


@pytest.mark.br("§2", "§8")
@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_registration(new_user, login_page, base_url, failure):
    page = login_page.page
    user = new_user()
    registration_page = login_page.open_registration()

    with broken(page, REGISTER, failure):
        registration_page.register(user)
        expect_clear_error(registration_page.error)
    expect(SuccessNotification(page).root).to_have_count(0)
    expect(registration_page.fields["name"]).to_have_value(user["name"])
    expect(registration_page.fields["email"]).to_have_value(user["email"])

    registration_page.register({"password": user["password"]})

    expect(SuccessNotification(page).title).to_have_text("Регистрация успешна")
    assert can_log_in(base_url, user)


# --- Окно брони ---


def expect_not_saved(form, data):
    """Ошибка видна, успеха нет, окно открыто, введённое на месте."""
    expect_clear_error(form.error)
    expect(SuccessNotification(form.page).root).to_have_count(0)
    expect(form.window).to_be_visible()
    for field, value in data.items():
        expect(form.fields[field]).to_have_value(str(value))


@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_new_booking(bookings_page, new_booking, saved_bookings, failure):
    data = new_booking(guests=2, notes="Поздний заезд")
    form = bookings_page.open_booking_form()

    with broken(bookings_page.page, CREATE_BOOKING, failure):
        form.create(data)
        expect_not_saved(form, data)
    assert saved_bookings() == []

    form.submit()

    expect(form.window).to_be_hidden()
    expect_row(bookings_page.row_of(data["email"]), {**data, "status": "pending"})
    [saved] = saved_bookings()
    assert saved.items() >= data.items()


@pytest.mark.parametrize("failure", **ERROR_OR_NO_NETWORK)
def test_edited_booking(open_bookings, create_booking, saved_bookings, booking_tag, failure):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    row = bookings_page.row_of(booking["id"])
    form = row.edit()
    expect(form.fields["name"]).to_have_value(booking["name"])
    changes = {"name": f"New {booking_tag}", "guests": 2, "notes": "Поздний заезд"}

    with broken(bookings_page.page, EDIT_BOOKING, failure):
        form.create(changes)
        expect_not_saved(form, changes)
    assert saved_bookings() == [booking]

    form.submit()

    expect(form.window).to_be_hidden()
    expect_row(row, {**booking, **changes})
    [saved] = saved_bookings()
    assert saved == {**booking, **changes, "updatedAt": saved["updatedAt"]}


def test_html_instead_of_created_booking(bookings_page, new_booking, saved_bookings):
    page = bookings_page.page
    data = new_booking()
    form = bookings_page.open_booking_form()

    with broken(page, CREATE_BOOKING, html_502):
        form.create(data)
        expect_not_saved(form, data)
    expect(page.get_by_role("heading", name=HTML_TEXT)).to_have_count(0)
    assert saved_bookings() == []

    form.submit()

    expect(form.window).to_be_hidden()
    expect(bookings_page.row_of(data["email"]).root).to_be_visible()
    assert len(saved_bookings()) == 1


@pytest.mark.br("BR-04")
def test_lost_answer_does_not_create_second_booking(bookings_page, new_booking, saved_bookings):
    page = bookings_page.page
    data = new_booking()
    form = bookings_page.open_booking_form()

    with broken(page, CREATE_BOOKING, answer_lost):
        form.create(data)
        expect_not_saved(form, data)
    [created] = saved_bookings()  # сервер бронь создал, а страница об этом не знает
    first_error = form.error.inner_text()

    with page.expect_response("**/api/bookings"):
        form.submit()

    # Номер на эти даты уже занят первой бронью: об этом говорит новая ошибка.
    expect(form.error).not_to_have_text(first_error)
    expect_not_saved(form, data)
    assert saved_bookings() == [created]

    form.cancel()
    bookings_page.refresh()
    expect_row(bookings_page.row_of(created["id"]), created)


# --- Действия в строке таблицы ---


@pytest.mark.br("BR-06", "BR-09")
@pytest.mark.parametrize(
    "action,request_,new_status",
    [
        ("confirm", CHANGE_STATUS, "confirmed"),
        ("cancel", CHANGE_STATUS, "cancelled"),
        ("delete", DELETE_BOOKING, None),
    ],
    ids=["confirm", "cancel", "delete"],
)
def test_row_action(
    open_bookings, create_booking, saved_bookings, booking_tag, action, request_, new_status
):
    is_admin = action == "delete"  # удаляет только admin (BR-09)
    booking = create_booking(USER)
    bookings_page = open_bookings(ADMIN if is_admin else USER, search=booking_tag)
    page, row = bookings_page.page, bookings_page.row_of(booking["id"])

    def act():
        window = getattr(row, action)()
        if window:  # отмену и удаление нужно подтвердить
            window.accept()

    with broken(page, request_, HTTP_500):
        act()
        expect_clear_error(ErrorNotification(page).root)
    expect(SuccessNotification(page).root).to_have_count(0)
    expect_status_and_actions(row, booking["status"], is_admin)
    assert saved_bookings() == [booking]

    act()

    if new_status:
        expect_status_and_actions(row, new_status)
        [saved] = saved_bookings()
        assert saved["status"] == new_status
    else:
        expect(row.root).to_have_count(0)
        assert saved_bookings() == []
