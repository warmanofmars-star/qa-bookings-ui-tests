"""BR-08 на экране: свои и чужие брони."""

import pytest
from playwright.sync_api import expect

from checks import expect_row
from config import ADMIN, OTHER_USER, USER

pytestmark = pytest.mark.br("BR-08", "§2")


def test_user_does_not_see_bookings_of_others(open_bookings, create_booking):
    own = create_booking(USER)
    # Чужая бронь новее, а новые идут первыми: если бы она была видна,
    # то стояла бы выше своей, то есть тоже на первой странице.
    other = create_booking(OTHER_USER)

    bookings_page = open_bookings(USER)

    expect(bookings_page.row_of(own["id"]).root).to_be_visible()
    expect(bookings_page.row_of(other["id"]).root).to_have_count(0)


def test_admin_sees_bookings_of_all_users(open_bookings, create_booking, booking_tag):
    bookings = [create_booking(USER), create_booking(OTHER_USER)]

    bookings_page = open_bookings(ADMIN, search=booking_tag)

    for booking in bookings:
        expect_row(bookings_page.row_of(booking["id"]), booking)


@pytest.mark.parametrize(
    "action,changes",
    [
        ("edit", {"guests": 2, "notes": "Изменил администратор"}),
        ("confirm", {"status": "confirmed"}),
        ("cancel", {"status": "cancelled"}),
    ],
    ids=["edit", "confirm", "cancel"],
)
def test_admin_manages_booking_of_user(
    open_bookings, create_booking, saved_bookings, api_as, booking_tag, action, changes
):
    booking = create_booking(USER)
    expected = {**booking, **changes}
    row = open_bookings(ADMIN, search=booking_tag).row_of(booking["id"])

    if action == "edit":
        form = row.edit()
        form.fill(changes)
        form.submit()
    elif action == "confirm":
        row.confirm()
    else:
        row.cancel().accept()

    expect_row(row, expected)
    # Сравниваются все поля, в том числе владелец (ownerId).
    [saved] = saved_bookings()
    assert saved == {**expected, "updatedAt": saved["updatedAt"]}
    assert saved in api_as(USER).last_bookings()
    expect_row(open_bookings(USER).row_of(booking["id"]), expected)
