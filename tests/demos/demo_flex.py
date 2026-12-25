"""FLEX занятия 1. Обычный прогон этот файл не собирает.

python -m pytest tests/demos/demo_flex.py
"""

from datetime import date, timedelta

import pytest
from playwright.sync_api import Page, expect

from config import USER


def log_in(page, email, password):
    page.goto("/")
    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(email)
    form.get_by_label("Пароль").fill(password)
    form.get_by_role("button", name="Войти").click()


@pytest.mark.parametrize(
    "email, password, message",
    [
        ("anna@qabookings.test", "wrong-password", "Email or password is incorrect"),
        ("nobody@qabookings.test", "Anna123!", "Email or password is incorrect"),
        ("", "", "Request validation failed"),
    ],
)
def test_login_is_rejected(page: Page, email, password, message):
    log_in(page, email, password)

    expect(page.get_by_test_id("login-error")).to_contain_text(message)
    expect(page.get_by_test_id("user-chip")).to_be_hidden()


def test_demo_account_button_fills_the_form(page: Page):
    page.goto("/")

    page.get_by_role("button", name="anna · Anna123!").click()

    expect(page.get_by_test_id("login-email")).to_have_value(USER["email"])
    expect(page.get_by_test_id("login-password")).to_have_value(USER["password"])


def test_user_can_log_out(page: Page):
    log_in(page, USER["email"], USER["password"])

    page.get_by_role("button", name="Выйти").click()

    expect(page.get_by_test_id("login-form")).to_be_visible()


def test_search_free_suites(page: Page):
    log_in(page, USER["email"], USER["password"])
    page.get_by_role("button", name="Номера").click()
    # далёкие даты: тесты модуля не бронируют дальше 2000 дней вперёд
    check_in = date.today() + timedelta(days=3000)
    check_out = check_in + timedelta(days=2)

    page.get_by_label("Заезд", exact=True).fill(check_in.isoformat())
    page.get_by_label("Выезд", exact=True).fill(check_out.isoformat())
    page.get_by_label("Категория").select_option("suite")
    page.get_by_role("button", name="Найти свободные").click()

    expect(page.get_by_test_id("room-card")).to_have_count(5)
    expect(page.get_by_test_id("rooms-summary")).to_contain_text("2 ноч.")
