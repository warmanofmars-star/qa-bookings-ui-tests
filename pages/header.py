"""Шапка приложения: кто вошёл и кнопка выхода."""

from playwright.sync_api import Page


class Header:
    def __init__(self, page: Page):
        self.user_block = page.get_by_test_id("user-chip")
        self.user_name = page.get_by_test_id("user-name")
        self.user_role = page.get_by_test_id("user-role")
        self.logout_button = page.get_by_role("button", name="Выйти")

    def logout(self):
        self.logout_button.click()
