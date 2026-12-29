"""Окно подтверждения: отмена и удаление брони."""

from playwright.sync_api import Page

from pages.step import step


class ConfirmWindow:
    def __init__(self, page: Page):
        self.window = page.get_by_role("alertdialog")
        self.text = self.window.get_by_test_id("confirm-text")
        # По test id: подпись зависит от действия («Отменить бронь», «Удалить»).
        self.accept_button = self.window.get_by_test_id("confirm-yes")
        self.decline_button = self.window.get_by_test_id("confirm-no")

    @step("Согласиться в окне подтверждения")
    def accept(self):
        self.accept_button.click()

    @step("Отказаться в окне подтверждения")
    def decline(self):
        self.decline_button.click()
