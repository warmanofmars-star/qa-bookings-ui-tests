"""BR-04 на экране. Полная матрица пересечений — в проекте qa-bookings-api-tests."""

import pytest
from playwright.sync_api import expect

from checks import submit_for_rejection
from config import OTHER_USER
from data.builders import shift_date

pytestmark = pytest.mark.br("BR-04")


def test_occupied_dates_are_rejected(bookings_page, new_booking, create_booking, saved_bookings):
    other = create_booking(OTHER_USER)
    # Заезд на второй день чужой брони.
    data = new_booking(
        {
            "roomNumber": other["roomNumber"],
            "checkIn": shift_date(other["checkIn"], 1),
            "checkOut": shift_date(other["checkOut"], 1),
        }
    )
    form = bookings_page.open_booking_form()

    form.fill(data)
    submit_for_rejection(form, saved_bookings, before=[other])

    expect(form.error).to_contain_text(f"Room {other['roomNumber']} is already booked")
    expect(form.window).to_be_visible()
    for field, value in data.items():
        expect(form.fields[field]).to_have_value(str(value))


def test_check_in_on_check_out_day_is_allowed(
    bookings_page, new_booking, create_booking, saved_bookings
):
    other = create_booking(OTHER_USER)
    data = new_booking(
        {
            "roomNumber": other["roomNumber"],
            "checkIn": other["checkOut"],
            "checkOut": shift_date(other["checkOut"], 2),
        }
    )
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    # Новые брони идут первыми.
    created, previous = saved_bookings()
    assert created.items() >= data.items()
    assert previous == other


def test_cancelled_booking_frees_the_room(
    bookings_page, new_booking, create_booking, saved_bookings, api_as
):
    other = create_booking(OTHER_USER)
    api_as(OTHER_USER).cancel(other["id"])
    data = new_booking({key: other[key] for key in ("roomNumber", "checkIn", "checkOut")})
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    created, cancelled = saved_bookings()
    assert created.items() >= data.items()
    assert (cancelled["id"], cancelled["status"]) == (other["id"], "cancelled")
