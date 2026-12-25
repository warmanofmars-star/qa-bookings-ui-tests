"""Раздел «Бронирования»: открывается сразу после входа."""

from playwright.sync_api import Locator, Page

from pages.booking_form import BookingForm


class BookingRow:
    """Одна строка таблицы."""

    def __init__(self, root: Locator):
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

    def row_of(self, guest_email: str) -> BookingRow:
        return BookingRow(self.rows.filter(has_text=guest_email))
