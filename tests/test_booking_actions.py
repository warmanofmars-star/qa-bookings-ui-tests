"""Кнопки в строке таблицы: набор для статуса и роли, смена статуса, удаление."""

import pytest
from playwright.sync_api import expect

from checks import expect_status_and_actions
from config import ADMIN, USER
from pages.notification import SuccessNotification


@pytest.mark.br("BR-06", "BR-07", "BR-09", "§2")
@pytest.mark.parametrize("status", ["pending", "confirmed", "cancelled"])
@pytest.mark.parametrize("user", [USER, ADMIN], ids=["user", "admin"])
def test_row_offers_only_allowed_actions(open_bookings, create_booking, booking_tag, user, status):
    booking = create_booking(user, status)

    row = open_bookings(user, search=booking_tag).row_of(booking["id"])

    expect_status_and_actions(row, status, is_admin=user is ADMIN)


@pytest.mark.br("BR-06")
@pytest.mark.parametrize(
    "before,after",
    [("pending", "confirmed"), ("pending", "cancelled"), ("confirmed", "cancelled")],
)
def test_status_is_changed(open_bookings, create_booking, saved_bookings, before, after):
    booking = create_booking(USER, before)
    bookings_page = open_bookings(USER)
    row = bookings_page.row_of(booking["id"])

    if after == "confirmed":
        row.confirm()
    else:
        row.cancel().accept()

    notification = SuccessNotification(bookings_page.page)
    expect(notification.title).to_have_text("Статус изменён")
    expect(notification.text).to_contain_text(after)
    expect_status_and_actions(row, after)
    [saved] = saved_bookings()
    assert saved == {**booking, "status": after, "updatedAt": saved["updatedAt"]}


@pytest.mark.br("BR-06")
def test_declined_cancellation_changes_nothing(open_bookings, create_booking, saved_bookings):
    booking = create_booking(USER)
    row = open_bookings(USER).row_of(booking["id"])
    confirmation = row.cancel()

    confirmation.decline()

    expect(confirmation.window).to_be_hidden()
    expect_status_and_actions(row, "pending")
    assert saved_bookings() == [booking]


@pytest.mark.br("BR-09")
def test_declined_deletion_keeps_booking(
    open_bookings, create_booking, saved_bookings, booking_tag
):
    booking = create_booking(ADMIN)
    row = open_bookings(ADMIN, search=booking_tag).row_of(booking["id"])
    confirmation = row.delete()
    expect(confirmation.text).to_contain_text(booking["id"])

    confirmation.decline()

    expect(confirmation.window).to_be_hidden()
    expect_status_and_actions(row, "pending", is_admin=True)
    assert saved_bookings() == [booking]


@pytest.mark.br("BR-09")
def test_admin_deletes_booking(open_bookings, create_booking, saved_bookings, booking_tag):
    kept = create_booking(ADMIN)
    booking = create_booking(ADMIN)
    bookings_page = open_bookings(ADMIN, search=booking_tag)
    row = bookings_page.row_of(booking["id"])
    confirmation = row.delete()
    expect(confirmation.text).to_contain_text(booking["id"])

    confirmation.accept()

    expect(SuccessNotification(bookings_page.page).title).to_have_text("Бронирование удалено")
    expect(row.root).to_have_count(0)
    # Соседняя строка на месте: таблица не пустая, удалена только нужная бронь.
    expect(bookings_page.row_of(kept["id"]).root).to_be_visible()
    assert saved_bookings() == [kept]


@pytest.mark.br("BR-04", "BR-09")
def test_deleted_booking_frees_the_dates(
    open_bookings, create_booking, new_booking, saved_bookings, booking_tag
):
    booking = create_booking(ADMIN)
    bookings_page = open_bookings(ADMIN, search=booking_tag)
    row = bookings_page.row_of(booking["id"])
    row.delete().accept()
    expect(row.root).to_have_count(0)
    data = new_booking({key: booking[key] for key in ("roomNumber", "checkIn", "checkOut")})
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(form.window).to_be_hidden()
    [created] = saved_bookings()
    assert created["id"] != booking["id"]
    assert created.items() >= data.items()
