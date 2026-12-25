"""ДЕМО: click ждёт, пока элемент станет доступен. Оба теста падают специально.

    python -m pytest tests/demos/demo_actionability.py --headed

Читаем в ошибке "Call log": что именно проверял Playwright.
"""

from playwright.sync_api import Page, expect

from config import USER


def test_demo_click_hidden_button(page: Page):
    page.goto("/")

    # кнопка регистрации есть в HTML, но вкладка скрыта
    page.get_by_test_id("register-submit").click(timeout=3000)


def test_demo_click_disabled_button(page: Page):
    page.goto("/")
    form = page.get_by_test_id("login-form")
    form.get_by_label("Email").fill(USER["email"])
    form.get_by_label("Пароль").fill(USER["password"])
    form.get_by_role("button", name="Войти").click()
    expect(page.get_by_test_id("booking-row").first).to_be_visible()

    # на первой странице кнопка "Назад" выключена
    page.get_by_test_id("page-prev").click(timeout=3000)
