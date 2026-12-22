"""ДЕМО: тест падает специально. Три поля с подписью Email.

    python -m pytest tests/demos/demo_strict_mode.py --headed
"""
from playwright.sync_api import Page


def test_demo_strict_mode(page: Page):
    page.goto("/")

    print("\nполей Email по label:", page.get_by_label("Email").count())
    print("полей Email по role:", page.get_by_role("textbox", name="Email").count())
    print("label Пароль:", page.get_by_label("Пароль").count())
    print("label Пароль, exact:", page.get_by_label("Пароль", exact=True).count())

    page.get_by_label("Email").fill("anna@qabookings.test")  # strict mode violation


