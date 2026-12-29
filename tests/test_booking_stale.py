"""Устаревшая страница: бронь изменилась на сервере, а таблица или форма уже открыта.

Проверяются только ошибка и отсутствие изменений. Остальное поведение
в требованиях не описано: docs/COVERAGE.md, Open questions.
"""

import pytest
from playwright.sync_api import expect

from checks import submit_for_rejection
from config import ADMIN, USER
from pages.notification import ErrorNotification


@pytest.mark.br("BR-06", "BR-07", "BR-11")
def test_cancelled_booking_cannot_be_confirmed(
    open_bookings, create_booking, saved_bookings, api_as
):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    row = bookings_page.row_of(booking["id"])
    expect(row.confirm_button).to_be_visible()
    cancelled = api_as(USER).cancel(booking["id"])

    row.confirm()

    error = ErrorNotification(bookings_page.page)
    expect(error.code).to_have_text("409 INVALID_STATUS_TRANSITION")
    assert saved_bookings() == [cancelled]


@pytest.mark.br("BR-07", "BR-11")
def test_cancelled_booking_cannot_be_saved(open_bookings, create_booking, saved_bookings, api_as):
    booking = create_booking(USER)
    form = open_bookings(USER).row_of(booking["id"]).edit()
    form.fill({"notes": "Поздний заезд"})
    cancelled = api_as(USER).cancel(booking["id"])

    submit_for_rejection(form, saved_bookings, before=[cancelled])

    expect(form.error).to_contain_text("A cancelled booking cannot be modified")


@pytest.mark.br("BR-09", "BR-11")
@pytest.mark.parametrize("action", ["edit", "confirm", "cancel", "delete"])
def test_action_on_deleted_booking_shows_error(
    open_bookings, create_booking, saved_bookings, api_as, booking_tag, action
):
    booking = create_booking(ADMIN)
    bookings_page = open_bookings(ADMIN, search=booking_tag)
    row = bookings_page.row_of(booking["id"])
    expect(row.root).to_be_visible()
    api_as(ADMIN).delete(booking["id"])

    if action == "edit":
        row.edit()
    elif action == "confirm":
        row.confirm()
    elif action == "cancel":
        row.cancel().accept()
    else:
        row.delete().accept()

    expect(ErrorNotification(bookings_page.page).code).to_have_text("404 NOT_FOUND")
    assert saved_bookings() == []


@pytest.mark.br("BR-09", "BR-11")
def test_deleted_booking_cannot_be_saved(open_bookings, create_booking, saved_bookings, api_as):
    booking = create_booking(USER)
    form = open_bookings(USER).row_of(booking["id"]).edit()
    form.fill({"notes": "Поздний заезд"})
    api_as(ADMIN).delete(booking["id"])

    submit_for_rejection(form, saved_bookings)

    expect(form.error).to_contain_text(f"Booking {booking['id']} not found")
