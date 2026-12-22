"""ДЕМО: rows.count() не ждёт, expect ждёт. Последний assert падает специально.

    python -m pytest tests/demos/demo_rows_count.py -s --headed
"""
from playwright.sync_api import Page, expect

from config import USER


def log_in(page):
    page.goto("/")
    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(USER["email"])
    form.get_by_label("Пароль").fill(USER["password"])
    form.get_by_role("button", name="Войти").click()


def test_demo_expect_waits(page: Page):
    log_in(page)
    rows = page.get_by_test_id("booking-row")

    print("\nсразу после клика:", rows.count())
    expect(rows.first).to_be_visible()
    print("после expect:", rows.count())


def test_demo_plain_assert_does_not_wait(page: Page):
    log_in(page)

    assert page.get_by_test_id("booking-row").count() > 0
