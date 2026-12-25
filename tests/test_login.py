import re

import pytest
from playwright.sync_api import Page, expect

from config import USER


def test_is_shown(page: Page):
    page.goto("/")

    expect(page).to_have_title(re.compile("QA Bookings"))
    expect(page.get_by_role("heading", name="Добро пожаловать")).to_be_visible()
    expect(page.get_by_role("button", name="Войти")).to_be_visible()


def test_user_can_log_in(page: Page):
    page.goto("/")

    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(USER["email"])
    form.get_by_label("Пароль").fill(USER["password"])
    form.get_by_role("button", name="Войти").click()

    expect(page.get_by_test_id("user-name")).to_have_text("Anna Levi")
    rows = page.get_by_test_id("booking-row")
    expect(rows.first).to_be_visible()
    assert rows.count() > 0


@pytest.mark.parametrize(
    "email,password,message",
    [
        (USER["email"], "wrong-password", "Email or password is incorrect"),
        ("nobody@gmail.com", USER["password"], "Email or password is incorrect"),
        ("", USER["password"], "Request validation failed"),
    ],
    ids=["wrong_password", "unknown_email", "empty_email"],
)
def test_login_is_rejected(page: Page, email, password, message):
    page.goto("/")

    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(email)
    form.get_by_label("Пароль").fill(password)
    form.get_by_role("button", name="Войти").click()

    expect(page.get_by_test_id("login-error")).to_contain_text(message)
    expect(form).to_be_visible()


def test_user_can_log_out(page: Page):
    page.goto("/")

    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(USER["email"])
    form.get_by_label("Пароль").fill(USER["password"])
    form.get_by_role("button", name="Войти").click()

    expect(page.get_by_test_id("user-name")).to_have_text("Anna Levi")

    page.get_by_role("button", name="Выйти").click()
    expect(page.get_by_test_id("login-form")).to_be_visible()


# def test_practice_locators(page:Page):
#     page.goto("/")
#
#     button = page.get_by_role("button",name="Войти")
#     expect(button).to_be_visible()
#
#     form = page.get_by_test_id("login-form")
#     expect(form).to_be_visible()
#
#     email = form.get_by_label("Email")
#     expect(email).to_be_visible()
#
#     page.get_by_test_id("login-form").get_by_label("Email")
#     page.get_by_role("textbox",name="Email")
#     page.get_by_test_id("login-email")
#
#
#     email.fill("test@gmail.com")
#     expect(email).to_have_value("test@gmail.com")
