"""Успешное создание брони через форму: значения на границах, которые должны проходить."""

from datetime import datetime

import pytest
from playwright.sync_api import expect

from checks import expect_row
from config import ADMIN, USER
from data.builders import free_slot, own_rooms, shift_date
from data.rooms import DELUXE, STANDARD, SUITE, expected_price
from pages.bookings_page import BookingsPage
from pages.notification import SuccessNotification


# Страница выбирается по имени фикстуры, browser_name нужен по той же причине,
# что и в test_session.py: иначе браузер перезапустится.
@pytest.mark.br("BR-05", "BR-08", "§2", "§4")
@pytest.mark.usefixtures("browser_name")
@pytest.mark.parametrize(
    "page_fixture,user", [("user_page", USER), ("admin_page", ADMIN)], ids=["user", "admin"]
)
def test_created_booking_is_shown(
    request, new_booking, saved_bookings, booking_tag, page_fixture, user
):
    data = new_booking(free_slot(nights=3, room=33), guests=2)
    page = request.getfixturevalue(page_fixture)
    bookings_page = BookingsPage(page)
    if user is ADMIN:
        # ADMIN видит брони всех процессов: без поиска новая строка может уйти с первой страницы.
        bookings_page.filter_by({"name": booking_tag})
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    notification = SuccessNotification(page)
    expect(notification.title).to_have_text("Бронирование создано")
    expect(notification.text).to_contain_text(data["name"])

    total = expected_price(data["roomNumber"], nights=3)
    expect_row(bookings_page.row_of(data["email"]), {**data, "status": "pending"})

    # На сервере то же самое, и бронь видна её создателю.
    [saved] = saved_bookings()
    assert saved.items() >= {**data, "nights": 3, "totalPrice": total, "status": "pending"}.items()
    assert saved in saved_bookings(user)


# Часовой пояс браузера — UTC, поэтому тест не зависит от того, в каком поясе показывать время
# (docs/COVERAGE.md, вопрос 21). Время берётся из ответа сервера на создание брони.
@pytest.mark.br("§4")
@pytest.mark.browser_context_args(timezone_id="UTC")
def test_creation_time_is_shown(open_bookings, create_booking):
    booking = create_booking(USER)
    created = datetime.fromisoformat(booking["createdAt"])

    row = open_bookings(USER).row_of(booking["id"])

    expect(row.created, "В строке нет времени создания брони").to_have_text(
        f"{created:%d.%m.%Y, %H:%M}"
    )


@pytest.mark.parametrize(
    "slot,changes",
    [
        pytest.param({"nights": 1}, {}, id="1_night", marks=pytest.mark.br("BR-02")),
        pytest.param({"nights": 30}, {}, id="30_nights", marks=pytest.mark.br("BR-02")),
        *(
            pytest.param(
                {"room": category.rooms[0]},
                {"guests": category.capacity},
                id=f"{category.name}_max_guests",
                marks=pytest.mark.br("BR-03", "§3"),
            )
            for category in (STANDARD, DELUXE, SUITE)
        ),
        pytest.param({}, {"name": "Li"}, id="name_2_chars", marks=pytest.mark.br("§4")),
        pytest.param({}, {"name": "N" * 100}, id="name_100_chars", marks=pytest.mark.br("§4")),
        pytest.param({}, {"notes": ""}, id="without_notes", marks=pytest.mark.br("§4")),
        pytest.param({}, {"notes": "Поздний заезд"}, id="with_notes", marks=pytest.mark.br("§4")),
        pytest.param({}, {"notes": "n" * 500}, id="notes_500_chars", marks=pytest.mark.br("§4")),
    ],
)
def test_valid_booking_is_saved(bookings_page, new_booking, saved_bookings, slot, changes):
    data = new_booking(free_slot(**slot), **changes)
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    expect(bookings_page.row_of(data["email"]).guest_name).to_have_text(data["name"])
    [saved] = saved_bookings()
    assert saved.items() >= data.items()


@pytest.mark.br("BR-02")
def test_check_in_today_is_allowed(bookings_page, new_booking, saved_bookings, api_as):
    api = api_as(USER)
    today = api.server_today()
    tomorrow = shift_date(today, 1)
    rooms = own_rooms(api.free_rooms(today, tomorrow))
    assert rooms, "Нет свободных номеров на сегодня, проверить заезд сегодня нельзя"
    data = new_booking({"roomNumber": rooms[0], "checkIn": today, "checkOut": tomorrow})
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    [saved] = saved_bookings()
    assert saved.items() >= data.items()


@pytest.mark.br("§4")
def test_notes_do_not_accept_501st_character(bookings_page):
    form = bookings_page.open_booking_form()
    notes = form.fields["notes"]
    notes.fill("n" * 500)

    notes.press_sequentially("x")

    expect(notes).to_have_value("n" * 500)
