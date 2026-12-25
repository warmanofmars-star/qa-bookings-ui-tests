"""Всплывающее уведомление об успехе в углу экрана."""

from playwright.sync_api import Page


class SuccessNotification:
    def __init__(self, page: Page):
        self.root = page.get_by_test_id("toast-success")
        self.title = self.root.get_by_test_id("toast-title")
        self.text = self.root.get_by_test_id("toast-text")
