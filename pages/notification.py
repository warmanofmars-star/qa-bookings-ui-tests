"""Всплывающие уведомления в углу экрана: об успехе и об ошибке."""

from playwright.sync_api import Page

from pages.step import step


class SuccessNotification:
    def __init__(self, page: Page):
        self.root = page.get_by_test_id("toast-success")
        self.title = self.root.get_by_test_id("toast-title")
        self.text = self.root.get_by_test_id("toast-text")


class ErrorNotification:
    def __init__(self, page: Page):
        self.root = page.get_by_test_id("toast-error")
        # HTTP-статус и код ошибки: «404 NOT_FOUND».
        self.code = self.root.get_by_test_id("toast-code")
        self.text = self.root.get_by_test_id("toast-text")
        self.close_button = self.root.get_by_role("button")

    @step("Закрыть сообщение об ошибке")
    def close(self):
        self.close_button.click()
