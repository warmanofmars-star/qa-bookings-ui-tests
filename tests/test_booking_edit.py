"""Изменение брони: форма, сохранение, отказ, закрытие окна."""

import pytest
from playwright.sync_api import expect

from checks import expect_rejected, expect_row, money, submit_for_rejection
from config import OTHER_USER, USER
from data.builders import free_slot, nights_between, own_rooms, shift_date
from data.rooms import ALL_ROOMS, DELUXE, STANDARD, SUITE, expected_price
from pages.booking_form import BookingForm
from pages.notification import SuccessNotification

FIELDS = ["name", "email", "roomNumber", "checkIn", "checkOut", "guests", "notes"]


def form_data(booking):
    """Из ответа сервера — только поля, которые есть в форме."""
    return {field: booking[field] for field in FIELDS}


def with_changes(booking, changes):
    """Какой бронь должна стать: цена пересчитана (BR-05), остальное прежнее."""
    result = {**booking, **changes}
    result["nights"] = nights_between(result["checkIn"], result["checkOut"])
    result["totalPrice"] = expected_price(result["roomNumber"], result["nights"])
    return result


def free_room(api, category, booking):
    """Номер категории, свободный на даты брони и на день после них."""
    rooms = api.free_rooms(booking["checkIn"], shift_date(booking["checkOut"], 1))
    return next(room for room in rooms if room in category.rooms)


def expect_updated(bookings_page, form, saved_bookings, expected):
    """Уведомление, строка таблицы и сервер показывают ожидаемую бронь."""
    expect(form.window).to_be_hidden()
    notification = SuccessNotification(bookings_page.page)
    expect(notification.title).to_have_text("Бронирование обновлено")
    expect(notification.text).to_contain_text(expected["name"])
    expect_row(bookings_page.row_of(expected["id"]), expected)
    [saved] = saved_bookings()
    assert saved == {**expected, "updatedAt": saved["updatedAt"]}


@pytest.mark.br("BR-05", "§4")
def test_edit_form_shows_booking(open_bookings, create_booking):
    slot = free_slot(nights=3, room=33)
    booking = create_booking(USER, slot=slot, guests=2, notes="Поздний заезд")

    form = open_bookings(USER).row_of(booking["id"]).edit()

    expect(form.heading).to_contain_text(booking["id"])
    for field, value in form_data(booking).items():
        expect(form.fields[field]).to_have_value(str(value))
    expect(form.price).to_have_text(money(expected_price(33, nights=3)))


@pytest.mark.br("BR-05", "§4")
@pytest.mark.parametrize("fields", [*([field] for field in FIELDS), FIELDS], ids=[*FIELDS, "all"])
def test_changed_fields_are_saved(
    open_bookings, create_booking, saved_bookings, booking_tag, api_as, fields
):
    slot = free_slot(nights=4, category=DELUXE)
    booking = create_booking(USER, slot=slot, guests=2, notes="Поздний заезд")
    new_values = {
        "name": f"Новое имя {booking_tag}",
        "email": f"new-{booking_tag}@autotest.qa",
        "roomNumber": free_room(api_as(USER), SUITE, booking),
        "checkIn": shift_date(booking["checkIn"], 2),
        "checkOut": shift_date(booking["checkOut"], 1),
        "guests": 1,
        "notes": "Нужна детская кроватка",
    }
    changes = {field: new_values[field] for field in fields}
    bookings_page = open_bookings(USER)
    form = bookings_page.row_of(booking["id"]).edit()

    form.fill(changes)
    form.submit()

    expect_updated(bookings_page, form, saved_bookings, with_changes(booking, changes))


@pytest.mark.br("§4")
def test_notes_can_be_cleared(open_bookings, create_booking, saved_bookings):
    booking = create_booking(USER, notes="Поздний заезд")
    bookings_page = open_bookings(USER)
    form = bookings_page.row_of(booking["id"]).edit()

    form.fill({"notes": ""})
    form.submit()

    expect_updated(bookings_page, form, saved_bookings, with_changes(booking, {"notes": ""}))


@pytest.mark.br("BR-05")
def test_price_follows_new_room_and_dates(open_bookings, create_booking, saved_bookings, api_as):
    booking = create_booking(USER, slot=free_slot(nights=4, room=30))
    changes = {
        "roomNumber": free_room(api_as(USER), SUITE, booking),
        "checkIn": shift_date(booking["checkIn"], 2),
        "checkOut": shift_date(booking["checkOut"], 1),
    }
    expected = with_changes(booking, changes)
    bookings_page = open_bookings(USER)
    form = bookings_page.row_of(booking["id"]).edit()
    expect(form.price).to_have_text(money(booking["totalPrice"]))

    form.fill(changes)
    expect(form.price).to_have_text(money(expected["totalPrice"]))
    form.submit()

    expect_updated(bookings_page, form, saved_bookings, expected)


@pytest.mark.br("BR-06")
def test_confirmed_booking_stays_confirmed(open_bookings, create_booking, saved_bookings):
    booking = create_booking(USER, "confirmed")
    changes = {"notes": "Поздний заезд", "guests": 2}
    bookings_page = open_bookings(USER)
    form = bookings_page.row_of(booking["id"]).edit()

    form.fill(changes)
    form.submit()

    # Статус confirmed входит в ожидаемые данные.
    expect_updated(bookings_page, form, saved_bookings, with_changes(booking, changes))


@pytest.mark.br("BR-04")
def test_new_dates_may_overlap_own_old_dates(open_bookings, create_booking, saved_bookings):
    booking = create_booking(USER, slot=free_slot(nights=4))
    changes = {field: shift_date(booking[field], 1) for field in ("checkIn", "checkOut")}
    bookings_page = open_bookings(USER)
    form = bookings_page.row_of(booking["id"]).edit()

    form.fill(changes)
    form.submit()

    expect_updated(bookings_page, form, saved_bookings, with_changes(booking, changes))


@pytest.mark.parametrize(
    "changes,nights,field",
    [
        pytest.param({"name": "N"}, 2, "name", id="name", marks=pytest.mark.br("§4", "BR-11")),
        pytest.param(
            {"email": "guest.autotest.qa"},
            2,
            "email",
            id="email",
            marks=pytest.mark.br("§4", "BR-11"),
        ),
        pytest.param({}, 0, "checkOut", id="0_nights", marks=pytest.mark.br("BR-02", "BR-11")),
        pytest.param({}, 31, "checkOut", id="31_nights", marks=pytest.mark.br("BR-02", "BR-11")),
    ],
)
def test_invalid_change_is_rejected(
    open_bookings, create_booking, saved_bookings, changes, nights, field
):
    booking = create_booking(USER)
    changes = {**changes, "checkOut": shift_date(booking["checkIn"], nights)}
    form = open_bookings(USER).row_of(booking["id"]).edit()

    form.fill(changes)
    submit_for_rejection(form, saved_bookings, before=[booking])

    expect_rejected(form, {**form_data(booking), **changes}, [field])


@pytest.mark.br("BR-02", "BR-11")
def test_check_in_cannot_be_moved_to_yesterday(
    open_bookings, create_booking, saved_bookings, api_as
):
    api = api_as(USER)
    today = api.server_today()
    tomorrow = shift_date(today, 1)
    rooms = own_rooms(api.free_rooms(today, tomorrow))
    assert rooms, "Нет свободных номеров на сегодня, проверить заезд вчера нельзя"
    slot = {"roomNumber": rooms[0], "checkIn": today, "checkOut": tomorrow}
    booking = create_booking(USER, slot=slot)
    changes = {"checkIn": shift_date(today, -1)}
    form = open_bookings(USER).row_of(booking["id"]).edit()

    form.fill(changes)
    submit_for_rejection(form, saved_bookings, before=[booking])

    expect_rejected(form, {**form_data(booking), **changes}, ["checkIn"])


@pytest.mark.br("BR-03", "BR-11")
def test_guests_must_fit_new_room(open_bookings, create_booking, saved_bookings, api_as):
    slot = free_slot(room=SUITE.rooms[0])
    booking = create_booking(USER, slot=slot, guests=SUITE.capacity)
    changes = {"roomNumber": free_room(api_as(USER), STANDARD, booking)}
    form = open_bookings(USER).row_of(booking["id"]).edit()

    form.fill(changes)
    submit_for_rejection(form, saved_bookings, before=[booking])

    expect_rejected(form, {**form_data(booking), **changes}, ["guests"])


@pytest.mark.br("BR-04", "BR-11")
@pytest.mark.parametrize("shift", [0, 1], ids=["same_dates", "partly_occupied"])
def test_booking_cannot_be_moved_to_occupied_dates(
    open_bookings, create_booking, saved_bookings, shift
):
    other = create_booking(OTHER_USER)
    booking = create_booking(USER)
    # shift=1: заезд на второй день чужой брони, выезд на день позже неё.
    changes = {
        "roomNumber": other["roomNumber"],
        "checkIn": shift_date(other["checkIn"], shift),
        "checkOut": shift_date(other["checkOut"], shift),
    }
    form = open_bookings(USER).row_of(booking["id"]).edit()

    form.fill(changes)
    # Новые брони идут первыми.
    submit_for_rejection(form, saved_bookings, before=[booking, other])

    expect(form.error).to_contain_text(f"Room {other['roomNumber']} is already booked")
    expect(form.window).to_be_visible()
    for field, value in {**form_data(booking), **changes}.items():
        expect(form.fields[field]).to_have_value(str(value))


# Требований к самому окну нет: ожидания заданы в постановке задачи.
@pytest.mark.parametrize(
    "close",
    [BookingForm.cancel, BookingForm.close, BookingForm.press_escape],
    ids=["cancel", "cross", "escape"],
)
def test_closed_edit_window_saves_nothing(open_bookings, create_booking, saved_bookings, close):
    booking = create_booking(USER)
    row = open_bookings(USER).row_of(booking["id"])
    form = row.edit()
    form.fill({"guests": 2, "notes": "Не сохранять"})

    close(form)

    expect(form.window).to_be_hidden()
    expect_row(row, booking)
    assert saved_bookings() == [booking]


@pytest.mark.parametrize(
    "finish",
    [BookingForm.submit, BookingForm.cancel, BookingForm.close, BookingForm.press_escape],
    ids=["save", "cancel", "cross", "escape"],
)
def test_new_booking_after_edit(open_bookings, create_booking, new_booking, saved_bookings, finish):
    booking = create_booking(USER)
    bookings_page = open_bookings(USER)
    new_form = bookings_page.open_booking_form()
    expect(new_form.room_options).to_have_count(len(ALL_ROOMS))
    initial = {name: field.input_value() for name, field in new_form.fields.items()}
    new_form.cancel()
    edit_form = bookings_page.row_of(booking["id"]).edit()
    edit_form.fill({"guests": 2, "notes": "Поздний заезд"})
    finish(edit_form)
    expect(edit_form.window).to_be_hidden()
    [old] = saved_bookings()

    bookings_page.open_booking_form()

    expect(new_form.window).to_be_visible()
    for name, value in initial.items():
        expect(new_form.fields[name]).to_have_value(value)

    data = new_booking()
    new_form.create(data)

    expect(new_form.window).to_be_hidden()
    created, previous = saved_bookings()
    assert created["id"] != old["id"]
    assert created.items() >= data.items()
    assert previous == old
