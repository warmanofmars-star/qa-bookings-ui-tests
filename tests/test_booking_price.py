"""Номера и предварительный расчёт цены в форме. Ожидания — из data/rooms.py."""

import pytest
from playwright.sync_api import expect

from data.builders import free_slot, shift_date
from data.rooms import ALL_ROOMS, category_of, expected_price


def money(amount):
    return f"${amount:,}"


@pytest.mark.br("BR-01", "§3")
def test_form_lists_all_rooms(bookings_page):
    labels = []
    for number in ALL_ROOMS:
        category = category_of(number)
        labels.append(
            f"№{number} · {category.name} · до {category.capacity} гост."
            f" · ${category.price_per_night}/ночь"
        )

    form = bookings_page.open_booking_form()

    expect(form.room_options).to_have_text(labels)


@pytest.mark.br("BR-05", "§3")
@pytest.mark.parametrize("nights", [1, 30])
@pytest.mark.parametrize("room", [1, 30, 31, 45, 46, 50])
def test_price_is_the_same_in_form_and_table(bookings_page, new_booking, room, nights):
    data = new_booking(free_slot(nights, room))
    price = money(expected_price(room, nights))
    form = bookings_page.open_booking_form()

    form.fill(data)
    expect(form.price).to_have_text(price)
    form.submit()

    expect(form.window).to_be_hidden()
    expect(bookings_page.row_of(data["email"]).total).to_have_text(
        f"{price} {nights} ноч.", use_inner_text=True
    )


@pytest.mark.br("BR-05")
def test_price_is_recalculated(bookings_page, new_booking):
    data = new_booking(free_slot(nights=2, room=30))
    form = bookings_page.open_booking_form()
    form.fill(data)
    expect(form.price).to_have_text(money(expected_price(30, nights=2)))

    form.fill({"roomNumber": 31})
    expect(form.price).to_have_text(money(expected_price(31, nights=2)))

    form.fill({"checkOut": shift_date(data["checkOut"], 3)})
    expect(form.price).to_have_text(money(expected_price(31, nights=5)))

    form.fill({"checkIn": shift_date(data["checkIn"], 1)})
    expect(form.price).to_have_text(money(expected_price(31, nights=4)))


# Только периоды, для которых число ночей посчитать нельзя. Про 31 ночь и заезд
# в прошлом требования молчат: docs/COVERAGE.md, Open questions.
@pytest.mark.br("BR-02", "BR-05")
@pytest.mark.parametrize(
    "field,days",
    [("checkOut", 0), ("checkOut", -1), ("checkIn", None), ("checkOut", None)],
    ids=["0_nights", "check_out_before_check_in", "empty_check_in", "empty_check_out"],
)
def test_price_is_hidden_for_wrong_dates(bookings_page, new_booking, field, days):
    data = new_booking()
    form = bookings_page.open_booking_form()
    form.fill(data)
    expect(form.price).to_be_visible()

    form.fill({field: "" if days is None else shift_date(data["checkIn"], days)})

    expect(form.price).to_be_hidden()
    expect(form.price_preview).not_to_contain_text("$")
