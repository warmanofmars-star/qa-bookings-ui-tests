"""Отказ в создании: ошибка в форме, подсветка полей, исправление."""

import re

import pytest
from playwright.sync_api import expect

from config import USER
from data.builders import free_slot, shift_date
from data.rooms import DELUXE, STANDARD, SUITE

HIGHLIGHTED = re.compile(r"\binvalid\b")


def expect_field_errors(form, fields):
    """В ошибке названы и подсвечены ровно эти поля."""
    expect(form.error).to_contain_text("Request validation failed")
    for field in fields:
        expect(form.error).to_contain_text(f"• {field}:")
        expect(form.fields[field]).to_have_class(HIGHLIGHTED)
    expect(form.highlighted_fields).to_have_count(len(fields))


def expect_rejected(form, data, fields):
    """Ошибка показана, окно открыто, введённые значения на месте."""
    expect_field_errors(form, fields)
    expect(form.window).to_be_visible()
    for field, value in data.items():
        expect(form.fields[field]).to_have_value(str(value))


def case(test_id, rule, fields, slot=None, **changes):
    """Строка таблицы: что меняем в правильной брони и какие поля должны быть в ошибке."""
    marks = pytest.mark.br(rule, "BR-11")
    return pytest.param(slot or {}, changes, fields, id=test_id, marks=marks)


@pytest.mark.parametrize(
    "slot,changes,fields",
    [
        case("0_nights", "BR-02", ["checkOut"], slot={"nights": 0}),
        case("31_nights", "BR-02", ["checkOut"], slot={"nights": 31}),
        case("check_out_before_check_in", "BR-02", ["checkOut"], slot={"nights": -1}),
        case("empty_check_in", "BR-02", ["checkIn"], checkIn=""),
        case("empty_check_out", "BR-02", ["checkOut"], checkOut=""),
        *(
            case(
                f"{category.name}_too_many_guests",
                "BR-03",
                ["guests"],
                slot={"room": category.rooms[0]},
                guests=category.capacity + 1,
            )
            for category in (STANDARD, DELUXE, SUITE)
        ),
        case("0_guests", "BR-03", ["guests"], guests=0),
        case("empty_guests", "BR-03", ["guests"], guests=""),
        case("empty_name", "§4", ["name"], name=""),
        case("name_1_char", "§4", ["name"], name="N"),
        case("name_101_chars", "§4", ["name"], name="N" * 101),
        case("name_of_spaces", "§4", ["name"], name="     "),
        case("empty_email", "§4", ["email"], email=""),
        case("email_without_at", "§4", ["email"], email="guest.autotest.qa"),
        case("email_without_domain", "§4", ["email"], email="guest@"),
        case("email_with_space", "§4", ["email"], email="new guest@autotest.qa"),
        case(
            "several_fields",
            "§4",
            ["name", "checkIn", "checkOut", "guests"],
            name="N",
            checkIn="",
            checkOut="",
            guests=0,
        ),
    ],
)
def test_invalid_booking_is_rejected(
    bookings_page, new_booking, saved_bookings, slot, changes, fields
):
    data = new_booking(free_slot(**slot), **changes)
    form = bookings_page.open_booking_form()

    form.create(data)

    expect_rejected(form, data, fields)
    assert saved_bookings() == []


@pytest.mark.br("BR-02", "BR-11")
def test_check_in_yesterday_is_rejected(bookings_page, new_booking, saved_bookings, api_as):
    api = api_as(USER)
    today = api.server_today()
    tomorrow = shift_date(today, 1)
    # Номер свободен, поэтому причина отказа — только дата.
    rooms = api.free_rooms(today, tomorrow)
    assert rooms, "Нет свободных номеров на сегодня, проверить заезд вчера нельзя"
    data = new_booking(
        {"roomNumber": rooms[0], "checkIn": shift_date(today, -1), "checkOut": tomorrow}
    )
    form = bookings_page.open_booking_form()

    form.create(data)

    expect_rejected(form, data, ["checkIn"])
    assert saved_bookings() == []


@pytest.mark.br("BR-11", "§4")
def test_errors_disappear_as_fields_are_fixed(bookings_page, new_booking, saved_bookings):
    good = new_booking()
    # Метка остаётся в email: уборка найдёт бронь, даже если форма её создаст.
    bad = {**good, "name": "N", "email": good["email"].replace("@", " ")}
    form = bookings_page.open_booking_form()
    form.create(bad)
    expect_rejected(form, bad, ["name", "email"])

    form.create({"name": good["name"]})

    expect_field_errors(form, ["email"])
    expect(form.error).not_to_contain_text("name:")
    assert saved_bookings() == []

    form.create({"email": good["email"]})

    expect(form.window).to_be_hidden()
    expect(form.error).to_have_text("")
    expect(form.highlighted_fields).to_have_count(0)
    [saved] = saved_bookings()
    assert saved.items() >= good.items()
