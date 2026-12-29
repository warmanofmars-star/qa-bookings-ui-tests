"""Раздел «Номера»: поиск свободных и карточки номеров."""

from playwright.sync_api import Locator, Page

from pages.booking_form import BookingForm
from pages.step import step


class RoomCard:
    """Карточка одного номера."""

    def __init__(self, root: Locator):
        self.root = root
        self.price = root.locator(".room-price > span")
        self.book_button = root.get_by_role("button", name="Забронировать")

    @step("Нажать «Забронировать» в карточке номера")
    def book(self) -> BookingForm:
        self.book_button.click()
        return BookingForm(self.root.page)


class RoomsPage:
    def __init__(self, page: Page):
        self.page = page
        form = page.get_by_test_id("availability-form")
        # Ключи — имена параметров запроса из openapi.yaml.
        self.fields = {
            "checkIn": form.get_by_label("Заезд"),
            "checkOut": form.get_by_label("Выезд"),
            "guests": form.get_by_label("Гостей"),
            "category": form.get_by_label("Категория"),
        }
        self.search_button = form.get_by_role("button", name="Найти свободные")
        self.show_all_button = form.get_by_role("button", name="Все номера")

        # Сколько номеров показано и на какой период.
        self.summary = page.get_by_test_id("rooms-summary")
        self.empty_message = page.get_by_test_id("rooms-empty")
        self.cards = page.get_by_test_id("room-card")
        # Одно и то же поле всех карточек по порядку.
        self.numbers = self.cards.locator(".num")
        self.categories = self.cards.locator(".cat")
        self.capacities = self.cards.get_by_text("гостей")
        self.prices = RoomCard(self.cards).price

    @step("Найти свободные номера")
    def search(self, values: dict):
        """Заполнить поля из values, остальные не трогать, и найти свободные номера."""
        for name, value in values.items():
            if name in ("guests", "category"):
                self.fields[name].select_option(str(value))
            else:
                self.fields[name].fill(value)
        self.search_button.click()

    @step("Показать все номера")
    def show_all(self):
        self.show_all_button.click()

    def card_of(self, room: int) -> RoomCard:
        number = self.page.get_by_text(f"№{room}", exact=True)
        return RoomCard(self.cards.filter(has=number))
