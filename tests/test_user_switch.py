"""BR-08: смена пользователя в одной вкладке, без перезагрузки страницы."""

import pytest
from playwright.sync_api import expect

from config import OTHER_USER, USER
from data.builders import free_slot
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage
from pages.statistics_page import StatisticsPage

STATISTICS_VALUES = 8  # всего, три статуса, выручка, три категории


def log_in(login_page, user):
    login_page.login(user["email"], user["password"])
    expect(Header(login_page.page).user_name).to_have_text(user["name"])


def statistics_texts(page):
    """Открыть «Статистику» впервые в этой вкладке и прочитать все числа."""
    Header(page).open_section("Статистика")
    values = StatisticsPage(page).values
    expect(values).to_have_count(STATISTICS_VALUES)
    return values.all_text_contents()


# Список отчётов здесь не проверяется: docs/COVERAGE.md, вопрос 30.
@pytest.mark.br("BR-08", "§8")
def test_next_user_does_not_see_data_of_previous_one(create_booking, new_context, login_page):
    # Дорогая бронь: статистика двух пользователей точно разная.
    user_booking = create_booking(USER, "confirmed", free_slot(nights=30, room=50))
    other_booking = create_booking(OTHER_USER)
    # Образец: статистика OTHER_USER во вкладке, где USER не входил.
    clean_login = LoginPage(new_context().new_page())
    clean_login.open()
    log_in(clean_login, OTHER_USER)
    other_statistics = statistics_texts(clean_login.page)

    page = login_page.page
    header = Header(page)
    bookings_page = BookingsPage(page)
    log_in(login_page, USER)
    expect(bookings_page.row_of(user_booking["id"]).root).to_be_visible()
    form = bookings_page.open_booking_form()
    form.fill({"name": user_booking["name"], "email": user_booking["email"]})
    form.cancel()
    assert statistics_texts(page) != other_statistics

    header.logout()
    log_in(login_page, OTHER_USER)

    # Своя бронь на экране — значит, список уже загружен для нового пользователя.
    expect(bookings_page.row_of(other_booking["id"]).root).to_be_visible()
    expect(bookings_page.row_of(user_booking["id"]).root).to_have_count(0)
    form = bookings_page.open_booking_form()
    expect(form.fields["name"]).to_have_value(OTHER_USER["name"])
    expect(form.fields["email"]).to_have_value(OTHER_USER["email"])
    form.cancel()
    header.open_section("Статистика")
    expect(StatisticsPage(page).values).to_have_text(other_statistics)
