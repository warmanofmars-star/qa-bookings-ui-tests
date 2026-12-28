"""Гость без входа: что ему доступно и что остаётся на экране после выхода.

Номера без входа (§2) проверяет test_rooms.py.
"""

import pytest
from playwright.sync_api import expect

from checks import expect_logged_out
from config import USER
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage


@pytest.mark.br("§2", "BR-08")
def test_guest_sees_only_login_and_registration(login_page):
    expect_logged_out(login_page.page)
    expect(login_page.registration_tab).to_be_visible()

    registration_page = login_page.open_registration()

    expect(registration_page.form).to_be_visible()
    header = Header(login_page.page)
    for section in ("Бронирования", "Статистика", "Отчёты"):
        expect(header.sections[section]).to_be_hidden()


@pytest.fixture
def logged_in_page(create_booking, login_page):
    """Вошёл USER, его бронь на экране. Вход свой: тест из него выйдет."""
    booking = create_booking(USER)
    login_page.login(USER["email"], USER["password"])
    page = login_page.page
    expect(BookingsPage(page).row_of(booking["id"]).root).to_be_visible()
    return page


def expect_no_user_data(page):
    expect_logged_out(page)
    # Данных нет не только на экране, но и в самой странице.
    expect(BookingsPage(page).rows).to_have_count(0)
    expect(Header(page).user_name).to_have_text("")


@pytest.mark.br("§8", "BR-08")
def test_reload_after_logout_does_not_return_user(logged_in_page):
    Header(logged_in_page).logout()
    expect(LoginPage(logged_in_page).form).to_be_visible()

    logged_in_page.reload()

    expect_no_user_data(logged_in_page)


@pytest.mark.br("§8", "BR-08")
def test_back_button_after_logout_does_not_return_user(logged_in_page):
    page = logged_in_page
    # В истории две страницы приложения с входом и документация между ними.
    page.goto("/api-docs")
    page.goto("/")
    expect(Header(page).user_name).to_have_text(USER["name"])
    Header(page).logout()
    expect(LoginPage(page).form).to_be_visible()

    page.go_back()
    page.go_back()

    expect_no_user_data(page)
