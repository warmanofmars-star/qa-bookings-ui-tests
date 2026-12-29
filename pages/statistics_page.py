"""Раздел «Статистика»: число броней и выручка."""

import re

from playwright.sync_api import Page

from pages.step import step


class StatisticsPage:
    def __init__(self, page: Page):
        self.page = page
        # Подпись о том, чьи брони учтены: только свои или всей гостиницы.
        self.scope = page.get_by_test_id("stats-scope")
        # Все числа раздела по порядку: всего, три статуса, выручка, три категории.
        self.values = page.get_by_test_id(re.compile(r"^stat-")).locator(".value, b")
        self.refresh_button = page.get_by_test_id("stats-refresh")

    @step("Обновить статистику")
    def refresh(self):
        self.refresh_button.click()
