"""Окно брони: закрытие без создания, чистая форма, двойной клик."""

import pytest
from playwright.sync_api import expect

from data.rooms import ALL_ROOMS
from pages.booking_form import BookingForm
from pages.notification import SuccessNotification

# Требований к самому окну нет: ожидания заданы в постановке задачи.


@pytest.mark.parametrize(
    "close",
    [BookingForm.cancel, BookingForm.close, BookingForm.press_escape],
    ids=["cancel", "cross", "escape"],
)
def test_closed_window_forgets_input(bookings_page, new_booking, saved_bookings, close):
    form = bookings_page.open_booking_form()
    expect(form.room_options).to_have_count(len(ALL_ROOMS))
    initial = {name: field.input_value() for name, field in form.fields.items()}
    # Ошибка нужна, чтобы проверить, что исчезает и она.
    form.create(new_booking(guests=0, notes="Поздний заезд"))
    expect(form.error).to_contain_text("guests")
    # Теперь данные верные: закрытие не должно их отправить.
    form.fill({"guests": 2})

    close(form)

    expect(form.window).to_be_hidden()
    assert saved_bookings() == []

    bookings_page.open_booking_form()
    for name, value in initial.items():
        expect(form.fields[name]).to_have_value(value)
    expect(form.error).to_have_text("")
    expect(form.highlighted_fields).to_have_count(0)


def test_double_click_creates_one_booking(bookings_page, new_booking, saved_bookings):
    data = new_booking()
    form = bookings_page.open_booking_form()
    form.fill(data)

    form.submit_button.dblclick()

    expect(form.window).to_be_hidden()
    expect(bookings_page.row_of(data["email"]).guest_name).to_have_count(1)
    expect(SuccessNotification(bookings_page.page).root).to_have_count(1)
    assert len(saved_bookings()) == 1
