"""Вход и выход через настоящую форму, без готового входа."""

import re

import pytest
from playwright.sync_api import expect

from config import USER
from pages.bookings_page import BookingsPage
from pages.header import Header


@pytest.mark.br("§8")
def test_login_page_is_shown(login_page):
    expect(login_page.page).to_have_title(re.compile("QA Bookings"))
    expect(login_page.heading).to_be_visible()
    expect(login_page.submit_button).to_be_visible()


@pytest.mark.br("§8")
def test_user_can_log_in(login_page):
    login_page.login(USER["email"], USER["password"])

    expect(Header(login_page.page).user_name).to_have_text(USER["name"])
    expect(BookingsPage(login_page.page).heading).to_be_visible()


@pytest.mark.br("§8", "BR-11")
@pytest.mark.parametrize(
    "email,password,message",
    [
        (USER["email"], "wrong-password", "Email or password is incorrect"),
        ("nobody@gmail.com", USER["password"], "Email or password is incorrect"),
        ("", USER["password"], "Request validation failed"),
    ],
    ids=["wrong_password", "unknown_email", "empty_email"],
)
def test_login_is_rejected(login_page, email, password, message):
    login_page.login(email, password)

    expect(login_page.error).to_contain_text(message)
    expect(login_page.form).to_be_visible()
    expect(Header(login_page.page).user_block).to_be_hidden()


# openapi.yaml: у LoginRequest.email формат email, поэтому это ошибка 400 с полем email,
# а не неверный пароль.
@pytest.mark.br("§8", "BR-11")
def test_wrong_email_format_is_named_in_error(login_page):
    login_page.login("not-an-email", USER["password"])

    expect(login_page.error, "В ошибке входа не сказано, что e-mail неверный").to_contain_text(
        "• email:"
    )
    expect(login_page.error).to_contain_text("Request validation failed")
    expect(login_page.form).to_be_visible()
    expect(Header(login_page.page).user_block).to_be_hidden()


@pytest.mark.br("§8")
def test_user_can_log_out(login_page):
    header = Header(login_page.page)
    login_page.login(USER["email"], USER["password"])
    expect(header.user_name).to_have_text(USER["name"])

    header.logout()

    expect(login_page.form).to_be_visible()
