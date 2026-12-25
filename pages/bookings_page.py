"""Раздел «Бронирования»: открывается сразу после входа."""

from playwright.sync_api import Page


class BookingsPage:
    def __init__(self, page: Page):
        self.heading = page.get_by_role("heading", name="Бронирования", exact=True)
        # Подпись о том, чьи брони видны: только свои или всех пользователей.
        self.scope = page.get_by_test_id("bookings-scope")
        self.rows = page.get_by_test_id("booking-row")
