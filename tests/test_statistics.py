"""Раздел «Статистика»: числа до и после действия.

На стенде есть и другие брони, поэтому сами числа не проверяются, только их изменение.
Числа ADMIN — по всем броням стенда, отобрать свои нельзя. Поэтому тесты с ними помечены serial.
"""

import pytest
from playwright.sync_api import expect

from checks import money
from config import ADMIN, OTHER_USER, USER
from data.builders import free_slot
from data.rooms import category_of, expected_price
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.statistics_page import StatisticsPage

pytestmark = pytest.mark.br("BR-10")

STATUSES = ["pending", "confirmed", "cancelled"]
CATEGORIES = ["standard", "deluxe", "suite"]
# Порядок чисел на экране.
VALUES = ["total", *STATUSES, "revenue", *CATEGORIES]


@pytest.fixture
def open_statistics(open_bookings):
    """Функция: открыть «Статистику» от имени USER или ADMIN."""

    def open_as(user):
        page = open_bookings(user).page
        Header(page).open_section("Статистика")
        return StatisticsPage(page)

    return open_as


def read_values(statistics):
    """Все числа с экрана. Только для первого открытия раздела: до ответа сервера он пуст."""
    expect(statistics.values).to_have_count(len(VALUES))
    texts = statistics.values.all_text_contents()
    numbers = [int(text.replace("$", "").replace(",", "")) for text in texts]
    return dict(zip(VALUES, numbers, strict=True))


def changed(values, **changes):
    """Ожидаемые числа: названные изменились на столько, остальные прежние."""
    return {name: value + changes.get(name, 0) for name, value in values.items()}


def expect_values(statistics, expected):
    """Все числа сравниваются одновременно: старые не смешаются с новыми."""
    texts = {**expected, "revenue": money(expected["revenue"])}
    expect(statistics.values).to_have_text([str(texts[name]) for name in VALUES])


def expect_deleted_not_counted(statistics, before, with_booking):
    """После удаления брони числа вернулись к прежним.

    Сначала отдельная проверка с понятным текстом: на экране уже не те числа, что были с бронью.
    """
    texts = {**with_booking, "revenue": money(with_booking["revenue"])}
    expect(statistics.values, "Удалённая бронь осталась в статистике").not_to_have_text(
        [str(texts[name]) for name in VALUES]
    )
    expect_values(statistics, before)


@pytest.mark.br("BR-08")
@pytest.mark.parametrize(
    "user,scope",
    [
        (USER, "По вашим бронированиям."),
        # serial: если во время запроса другой процесс меняет брони, сервер отдаёт числа
        # за разные моменты, и сумма по статусам или категориям не равна total.
        pytest.param(ADMIN, "По всем бронированиям гостиницы (admin).", marks=pytest.mark.serial),
    ],
    ids=["user", "admin"],
)
def test_total_is_sum_of_parts(open_statistics, create_booking, user, scope):
    create_booking(user)  # хотя бы одна бронь есть всегда

    statistics = open_statistics(user)

    values = read_values(statistics)
    assert values["total"] > 0
    assert values["total"] == sum(values[status] for status in STATUSES)
    assert values["total"] == sum(values[category] for category in CATEGORIES)
    expect(statistics.scope).to_have_text(scope)


@pytest.mark.parametrize("room", [1, 34, 47], ids=CATEGORIES)
def test_refresh_counts_new_booking(open_statistics, create_booking, room):
    statistics = open_statistics(USER)
    before = read_values(statistics)
    create_booking(USER, slot=free_slot(room=room))

    statistics.refresh()

    expect_values(statistics, changed(before, total=1, pending=1, **{category_of(room).name: 1}))


@pytest.mark.br("BR-05", "BR-06")
@pytest.mark.parametrize(
    "old,new,revenue_sign",
    [("pending", "confirmed", 1), ("confirmed", "cancelled", -1), ("pending", "cancelled", 0)],
)
def test_revenue_counts_only_confirmed(open_statistics, create_booking, old, new, revenue_sign):
    booking = create_booking(USER, old, free_slot(nights=3, room=48))
    statistics = open_statistics(USER)
    before = read_values(statistics)
    header = Header(statistics.page)
    header.open_section("Бронирования")
    row = BookingsPage(statistics.page).row_of(booking["id"])

    if new == "confirmed":
        row.confirm()
    else:
        row.cancel().accept()
    expect(row.status).to_have_text(new)
    header.open_section("Статистика")

    revenue = revenue_sign * expected_price(48, nights=3)
    expect_values(statistics, changed(before, revenue=revenue, **{old: -1, new: 1}))


# serial: числа ADMIN до и после сравниваются точно, а брони других процессов их меняют.
@pytest.mark.serial
@pytest.mark.br("BR-09")
def test_deleted_booking_is_not_counted(open_statistics, create_booking):
    statistics = open_statistics(ADMIN)
    before = read_values(statistics)
    booking = create_booking(USER, "confirmed", free_slot(nights=3, room=35))
    statistics.refresh()
    revenue = expected_price(35, nights=3)
    with_booking = changed(before, total=1, confirmed=1, deluxe=1, revenue=revenue)
    expect_values(statistics, with_booking)
    header = Header(statistics.page)
    header.open_section("Бронирования")
    row = BookingsPage(statistics.page).row_of(booking["id"])

    row.delete().accept()
    expect(row.root).to_have_count(0)
    header.open_section("Статистика")

    expect_deleted_not_counted(statistics, before, with_booking)


# Без serial: брони USER создаёт только свой процесс.
@pytest.mark.br("BR-09")
def test_deleted_booking_is_not_counted_for_owner(open_statistics, create_booking, api_as):
    statistics = open_statistics(USER)
    before = read_values(statistics)
    booking = create_booking(USER, "confirmed", free_slot(nights=3, room=35))
    statistics.refresh()
    revenue = expected_price(35, nights=3)
    with_booking = changed(before, total=1, confirmed=1, deluxe=1, revenue=revenue)
    expect_values(statistics, with_booking)
    api_as(ADMIN).delete(booking["id"])

    statistics.refresh()

    expect_deleted_not_counted(statistics, before, with_booking)


# serial: числа ADMIN до и после сравниваются точно, а брони других процессов их меняют.
@pytest.mark.serial
@pytest.mark.br("BR-08")
def test_booking_of_other_user_is_counted_only_for_admin(open_statistics, create_booking):
    user_statistics = open_statistics(USER)
    admin_statistics = open_statistics(ADMIN)
    user_before = read_values(user_statistics)
    admin_before = read_values(admin_statistics)
    create_booking(OTHER_USER, "confirmed", free_slot(nights=3, room=37))
    # Своя бронь показывает, что числа на экране USER уже новые, а не прежние.
    create_booking(USER, slot=free_slot())

    user_statistics.refresh()
    admin_statistics.refresh()

    expect_values(user_statistics, changed(user_before, total=1, pending=1, standard=1))
    both = dict(total=2, pending=1, confirmed=1, standard=1, deluxe=1)
    revenue = expected_price(37, nights=3)
    expect_values(admin_statistics, changed(admin_before, revenue=revenue, **both))
