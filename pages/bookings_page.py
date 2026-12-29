"""Раздел «Бронирования»: открывается сразу после входа."""

import re

from playwright.sync_api import Locator, Page

from pages.booking_form import BookingForm
from pages.confirm_window import ConfirmWindow


class BookingRow:
    """Одна строка таблицы."""

    def __init__(self, root: Locator):
        self.root = root
        self.guest_name = root.get_by_test_id("booking-guest-name")
        self.guest_email = root.get_by_test_id("booking-guest-email")
        self.room = root.get_by_test_id("booking-room")
        self.category = root.locator(".room-cell span")
        self.check_in = root.get_by_test_id("booking-checkin")
        self.check_out = root.get_by_test_id("booking-checkout")
        self.guests = root.get_by_test_id("booking-guests")
        # Сумма и число ночей показаны в одной ячейке.
        self.total = root.get_by_test_id("booking-total")
        self.status = root.get_by_test_id("booking-status")
        self.created = root.get_by_test_id("booking-created")
        self.actions = root.get_by_role("button")
        self.edit_button = root.get_by_role("button", name="Изменить")
        self.confirm_button = root.get_by_role("button", name="Подтвердить")
        self.cancel_button = root.get_by_role("button", name="Отменить")
        self.delete_button = root.get_by_role("button", name="Удалить")

    def edit(self) -> BookingForm:
        self.edit_button.click()
        return BookingForm(self.root.page, title="Изменение бронирования", submit="Сохранить")

    def confirm(self):
        self.confirm_button.click()

    def cancel(self) -> ConfirmWindow:
        self.cancel_button.click()
        return ConfirmWindow(self.root.page)

    def delete(self) -> ConfirmWindow:
        self.delete_button.click()
        return ConfirmWindow(self.root.page)


class BookingsPage:
    def __init__(self, page: Page):
        self.page = page
        self.heading = page.get_by_role("heading", name="Бронирования", exact=True)
        # Подпись о том, чьи брони видны: только свои или всех пользователей.
        self.scope = page.get_by_test_id("bookings-scope")
        self.rows = page.get_by_test_id("booking-row")
        self.guest_names = self.rows.get_by_test_id("booking-guest-name")
        self.empty_message = page.get_by_test_id("bookings-empty")
        self.new_booking_button = page.get_by_role("button", name="Новое бронирование")

        filters = page.get_by_test_id("bookings-filters")
        # Ключи — имена параметров запроса из openapi.yaml.
        self.filters = {
            "name": filters.get_by_label("Поиск по имени гостя"),
            "status": filters.get_by_label("Статус"),
            "roomNumber": filters.get_by_label("Номер"),
            "checkInFrom": filters.get_by_label("Заезд с"),
            "checkInTo": filters.get_by_label("Заезд по"),
        }
        self.reset_button = filters.get_by_role("button", name="Сбросить")
        self.refresh_button = filters.get_by_role("button", name="Обновить")

        # Ключи — значения параметра sort. Имя заголовка включает стрелку: «Гость ▲».
        self.sort_headers = {
            "name": page.get_by_role("columnheader", name="Гость"),
            "checkIn": page.get_by_role("columnheader", name="Заезд"),
            "totalPrice": page.get_by_role("columnheader", name="Сумма"),
            "createdAt": page.get_by_role("columnheader", name="Создано"),
        }

        self.counter = page.get_by_test_id("pagination-info")
        self.page_number = page.get_by_test_id("page-current")
        self.page_size = page.get_by_label("На странице")
        self.previous_button = page.get_by_role("button", name="Назад")
        self.next_button = page.get_by_role("button", name="Вперёд")

    def open_booking_form(self) -> BookingForm:
        self.new_booking_button.click()
        return BookingForm(self.page)

    def filter_by(self, values: dict):
        """Заполнить фильтры из values, остальные не трогать.

        Поиск уходит на сервер не сразу, а через долю секунды после ввода. Ждём отправки
        каждого запроса: иначе он уйдёт уже во время следующего действия теста.
        """
        for name, value in values.items():
            with self.page.expect_request(re.compile(rf"/api/bookings\?(.*&)?{name}=")):
                if name == "status":
                    self.filters[name].select_option(value)
                else:
                    self.filters[name].fill(str(value))

    def reset_filters(self):
        self.reset_button.click()

    def refresh(self):
        self.refresh_button.click()

    def click_sort(self, column: str):
        self.sort_headers[column].click()

    def set_page_size(self, size: int):
        self.page_size.select_option(str(size))

    def next_page(self):
        self.next_button.click()

    def previous_page(self):
        self.previous_button.click()

    def row_of(self, text: str) -> BookingRow:
        """Строка по email гостя или id брони. Если email меняется, нужен id."""
        return BookingRow(self.rows.filter(has_text=text))
