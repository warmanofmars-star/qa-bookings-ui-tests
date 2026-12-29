"""Шапка приложения: меню разделов, кто вошёл и кнопка выхода."""

from playwright.sync_api import Page

from pages.step import step


class Header:
    def __init__(self, page: Page):
        menu = page.get_by_role("navigation")
        # Ключи — названия разделов в меню.
        self.sections = {
            "Бронирования": page.get_by_test_id("view-bookings"),
            "Номера": page.get_by_test_id("view-rooms"),
            "Статистика": page.get_by_test_id("view-statistics"),
            "Отчёты": page.get_by_test_id("view-reports"),
        }
        self.menu_items = menu.get_by_role("button")
        self.active_menu_items = menu.locator(".active")
        self.user_block = page.get_by_test_id("user-chip")
        self.user_name = page.get_by_test_id("user-name")
        self.user_role = page.get_by_test_id("user-role")
        self.logout_button = page.get_by_role("button", name="Выйти")

    @step("Открыть раздел «{name}»")
    def open_section(self, name: str):
        self.menu_items.filter(has_text=name).click()

    @step("Выйти из приложения")
    def logout(self):
        self.logout_button.click()
