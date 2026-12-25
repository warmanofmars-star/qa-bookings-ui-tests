"""Раздел «Бронирования»: открывается сразу после входа."""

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
        self.new_booking_button = page.get_by_role("button", name="Новое бронирование")

    def open_booking_form(self) -> BookingForm:
        self.new_booking_button.click()
        return BookingForm(self.page)

    def row_of(self, text: str) -> BookingRow:
        """Строка по email гостя или id брони. Если email меняется, нужен id."""
        return BookingRow(self.rows.filter(has_text=text))
