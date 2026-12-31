"""Таблица броней: поиск, фильтры, сортировка, страницы, обновление.

Набор броней создаётся один раз на файл, и тесты его только читают. Тесты, которые
меняют данные, создают свои брони. Ожидаемый список считается из отправленных данных.
"""

import re
from typing import NamedTuple

import pytest
from playwright.sync_api import expect

from config import ADMIN, OTHER_USER, USER
from data.builders import nights_between
from data.rooms import expected_price
from data.table_set import foreign_booking, own_bookings
from failures import wait_held
from pages.bookings_page import BookingsPage
from pages.notification import ErrorNotification, SuccessNotification

pytestmark = pytest.mark.br("§6")

ALL_ON_ONE_PAGE = 50
COLUMN_TITLES = {
    "name": "Гость",
    "checkIn": "Заезд",
    "totalPrice": "Сумма",
    "createdAt": "Создано",
}


class TableSet(NamedTuple):
    tag: str
    own: list  # брони USER в порядке создания
    foreign: dict  # бронь OTHER_USER, создана последней


@pytest.fixture(scope="module")
def table_set(module_booking_tag, save_booking):
    """Общий набор броней, только для чтения."""

    def save(user, data, status):
        save_booking(user, status, data)
        return {**data, "status": status}

    tag = module_booking_tag
    own = [save(USER, data, status) for data, status in own_bookings(tag)]
    return TableSet(tag, own, save(OTHER_USER, *foreign_booking(tag)))


@pytest.fixture
def table(open_bookings, table_set) -> BookingsPage:
    """Таблица USER: только брони набора, все на одной странице."""
    return open_table(open_bookings(USER), table_set.tag, newest_first(table_set.own))


def open_table(bookings_page, tag, expected):
    bookings_page.filter_by({"name": tag})
    bookings_page.set_page_size(ALL_ON_ONE_PAGE)
    expect_table(bookings_page, expected)
    return bookings_page


def newest_first(bookings):
    return list(reversed(bookings))


def matching(bookings, filters):
    """Брони, которые по §6 подходят под все фильтры сразу, новые первыми."""
    checks = {
        "name": lambda booking, value: value.lower() in booking["name"].lower(),
        "status": lambda booking, value: booking["status"] == value,
        "roomNumber": lambda booking, value: booking["roomNumber"] == value,
        "checkInFrom": lambda booking, value: booking["checkIn"] >= value,
        "checkInTo": lambda booking, value: booking["checkIn"] <= value,
    }
    return [
        booking
        for booking in newest_first(bookings)
        if all(checks[name](booking, value) for name, value in filters.items())
    ]


def total_price(booking):
    nights = nights_between(booking["checkIn"], booking["checkOut"])
    return expected_price(booking["roomNumber"], nights)


def sorted_by(bookings, column, descending=False):
    if column == "createdAt":  # bookings идут в порядке создания
        return newest_first(bookings) if descending else list(bookings)
    keys = {
        "name": lambda booking: booking["name"],
        "checkIn": lambda booking: booking["checkIn"],
        "totalPrice": total_price,
    }
    return sorted(bookings, key=keys[column], reverse=descending)


def names(bookings):
    return [booking["name"] for booking in bookings]


def expect_table(table, expected, size=ALL_ON_ONE_PAGE, page=1):
    """На странице page ровно эти строки в этом порядке; счётчик и кнопки им соответствуют."""
    start = (page - 1) * size
    shown = expected[start : start + size]
    pages = (len(expected) + size - 1) // size
    expect(table.guest_names).to_have_text(names(shown))
    expect(table.counter).to_have_text(
        f"Показано {start + 1}–{start + len(shown)} из {len(expected)}"
    )
    expect(table.page_number).to_have_text(f"{page} / {pages}")
    expect(table.previous_button).to_be_enabled(enabled=page > 1)
    expect(table.next_button).to_be_enabled(enabled=page < pages)


# --- Поиск по имени ---


@pytest.mark.parametrize("part", ["pan", "STEPAN"], ids=["part_of_name", "other_case"])
def test_search_by_name(table, table_set, part):
    table.filter_by({"name": f"{part} {table_set.tag}"})

    expect_table(table, [booking for booking in table_set.own if "Stepan" in booking["name"]])


def test_search_in_cyrillic(open_bookings, create_booking, booking_tag):
    booking = create_booking(USER, name=f"Анна Ковалёва {booking_tag}")
    create_booking(USER, name=f"Мария Ковальчук {booking_tag}")
    bookings_page = open_bookings(USER)

    bookings_page.filter_by({"name": f"КОВАЛЁВА {booking_tag}"})

    expect_table(bookings_page, [booking], size=10)


def test_nothing_found(table, table_set):
    table.filter_by({"name": f"Nobody {table_set.tag}"})

    expect(table.empty_message).to_have_text("Бронирований не найдено")
    expect(table.rows).to_have_count(0)
    expect(table.counter).to_have_text("Показано 0–0 из 0")


@pytest.mark.parametrize("char", ["&", "+", "%", "#"])
def test_search_with_special_character(open_bookings, create_booking, booking_tag, char):
    booking = create_booking(USER, name=f"R{char}D {booking_tag}")
    # Найдётся вместо нужной, если символ потеряется или «+» превратится в пробел.
    create_booking(USER, name=f"R D {booking_tag}")
    bookings_page = open_bookings(USER)

    bookings_page.filter_by({"name": booking["name"]})

    expect_table(bookings_page, [booking], size=10)


# --- Фильтры ---


@pytest.mark.parametrize("status", ["pending", "confirmed", "cancelled"])
def test_filter_by_status(table, table_set, status):
    table.filter_by({"status": status})

    expect_table(table, matching(table_set.own, {"status": status}))


def test_filter_by_room(table, table_set):
    table.filter_by({"roomNumber": 36})

    expect_table(table, matching(table_set.own, {"roomNumber": 36}))


# Числа — места в списке дат заезда по возрастанию. Границы — даты настоящих броней,
# поэтому видно, что граница включена.
@pytest.mark.parametrize(
    "borders",
    [
        {"checkInFrom": 8},
        {"checkInTo": 8},
        {"checkInFrom": 5, "checkInTo": 12},
        {"checkInFrom": 8, "checkInTo": 8},
    ],
    ids=["from", "to", "from_and_to", "one_day"],
)
def test_filter_by_check_in(table, table_set, borders):
    dates = sorted(booking["checkIn"] for booking in table_set.own)
    filters = {name: dates[place] for name, place in borders.items()}

    table.filter_by(filters)

    expect_table(table, matching(table_set.own, filters))


def all_filters(table_set):
    """Все пять фильтров. Подходят две брони: Bogdan и Stepan."""
    check_in = {booking["name"].split()[0]: booking["checkIn"] for booking in table_set.own}
    return {
        "name": f"an {table_set.tag}",
        "status": "pending",
        "roomNumber": 36,
        "checkInFrom": check_in["Bogdan"],
        "checkInTo": check_in["Stepan"],
    }


def test_all_filters_work_together(table, table_set):
    filters = all_filters(table_set)
    expected = matching(table_set.own, filters)
    # Проверка набора: без любого из фильтров список был бы другим.
    for name in filters:
        others = {key: value for key, value in filters.items() if key != name}
        assert matching(table_set.own, others) != expected, f"Фильтр {name} ничего не меняет"

    table.filter_by(filters)

    expect_table(table, expected)


@pytest.mark.br("BR-01", "BR-11")
@pytest.mark.parametrize("room", [0, 51])
def test_wrong_room_in_filter_shows_error(table, room):
    table.filter_by({"roomNumber": room})

    error = ErrorNotification(table.page)
    expect(error.code).to_have_text("400 VALIDATION_ERROR")
    expect(error.text).to_contain_text("roomNumber must be an integer between 1 and 50")


def test_reset_clears_filters_and_sorting(open_bookings, table_set):
    # Без поиска по метке: после сброса в списке есть и учебные брони, но набор новее их.
    newest = names(newest_first(table_set.own))[:10]
    bookings_page = open_bookings(USER)
    expect(bookings_page.guest_names).to_have_text(newest)
    full_counter = bookings_page.counter.inner_text()
    filters = all_filters(table_set)
    bookings_page.filter_by(filters)
    bookings_page.click_sort("name")
    found = sorted_by(matching(table_set.own, filters), "name")
    expect_table(bookings_page, found, size=10)

    bookings_page.reset_filters()

    for field in bookings_page.filters.values():
        expect(field).to_have_value("")
    expect(bookings_page.sort_headers["createdAt"]).to_have_accessible_name("Создано ▼")
    expect(bookings_page.guest_names).to_have_text(newest)
    expect(bookings_page.counter).to_have_text(full_counter)


# --- Сортировка ---


def test_newest_bookings_are_first_by_default(open_bookings, table_set):
    bookings_page = open_bookings(USER)

    bookings_page.filter_by({"name": table_set.tag})

    expect_table(bookings_page, newest_first(table_set.own), size=10)
    expect(bookings_page.sort_headers["createdAt"]).to_have_accessible_name("Создано ▼")


@pytest.mark.parametrize("column", COLUMN_TITLES)
def test_sorting(table, table_set, column):
    table.click_sort(column)

    expect_table(table, sorted_by(table_set.own, column))
    expect(table.sort_headers[column]).to_have_accessible_name(f"{COLUMN_TITLES[column]} ▲")

    table.click_sort(column)

    expect_table(table, sorted_by(table_set.own, column, descending=True))
    expect(table.sort_headers[column]).to_have_accessible_name(f"{COLUMN_TITLES[column]} ▼")


def test_sorting_is_kept_with_filter(table, table_set):
    table.click_sort("totalPrice")
    expect_table(table, sorted_by(table_set.own, "totalPrice"))

    table.filter_by({"status": "pending"})

    pending = matching(table_set.own, {"status": "pending"})
    expect_table(table, sorted_by(pending, "totalPrice"))


# --- Страницы ---


@pytest.mark.parametrize("size", [5, 10, 20, 50])
def test_pages_show_every_booking_once(table, table_set, size):
    expected = newest_first(table_set.own)
    last_page = (len(expected) + size - 1) // size

    table.set_page_size(size)

    # Страницы — соседние части одного списка, поэтому каждая бронь встретится ровно один раз.
    expect_table(table, expected, size, page=1)
    for page in range(2, last_page + 1):
        table.next_page()
        expect_table(table, expected, size, page)
    for page in range(last_page - 1, 0, -1):
        table.previous_page()
        expect_table(table, expected, size, page)


@pytest.mark.parametrize("change", ["filter", "sorting", "page_size"])
def test_change_returns_to_first_page(table, table_set, change):
    expected, size = newest_first(table_set.own), 5
    table.set_page_size(size)
    expect_table(table, expected, size)
    table.next_page()
    expect_table(table, expected, size, page=2)

    if change == "filter":
        table.filter_by({"status": "pending"})
        expected = matching(table_set.own, {"status": "pending"})
    elif change == "sorting":
        table.click_sort("name")
        expected = sorted_by(table_set.own, "name")
    else:
        size = 10
        table.set_page_size(size)

    expect_table(table, expected, size, page=1)


# --- Обновление списка и действия ---


def test_refresh_shows_new_booking_and_keeps_filters(open_bookings, create_booking, booking_tag):
    old = create_booking(USER, name=f"Old {booking_tag}")
    bookings_page = open_bookings(USER)
    filters = {"name": booking_tag, "status": "pending"}
    bookings_page.filter_by(filters)
    expect_table(bookings_page, [old], size=10)
    new = create_booking(USER, name=f"New {booking_tag}")
    create_booking(USER, "confirmed", name=f"Confirmed {booking_tag}")

    bookings_page.refresh()

    expect_table(bookings_page, [new, old], size=10)
    for name, value in filters.items():
        expect(bookings_page.filters[name]).to_have_value(value)


@pytest.mark.br("BR-06")
def test_cancelled_booking_leaves_pending_filter(open_bookings, create_booking, booking_tag):
    kept = create_booking(USER, name=f"Kept {booking_tag}")
    booking = create_booking(USER, name=f"Cancelled {booking_tag}")
    bookings_page = open_bookings(USER)
    bookings_page.filter_by({"name": booking_tag, "status": "pending"})
    expect_table(bookings_page, [booking, kept], size=10)

    bookings_page.row_of(booking["id"]).cancel().accept()

    expect_table(bookings_page, [kept], size=10)


@pytest.mark.br("BR-09")
def test_only_booking_on_last_page_is_deleted(open_bookings, create_booking, booking_tag):
    size = 5
    created = [create_booking(USER, name=f"Guest {n} {booking_tag}") for n in range(size + 1)]
    [deleted, *left] = created
    table = open_bookings(ADMIN)
    table.filter_by({"name": booking_tag})
    table.set_page_size(size)
    expect_table(table, newest_first(created), size)
    table.next_page()
    expect_table(table, newest_first(created), size, page=2)
    row = table.row_of(deleted["id"])

    row.delete().accept()

    expect(row.root).to_have_count(0)
    # Таблица загрузилась: в ней есть строки или сообщение, что броней нет.
    expect(table.rows.or_(table.empty_message).first).to_be_visible()
    expect(table.empty_message, "Брони остались, а таблица сообщает, что их нет").to_have_count(0)
    # Осталось пять броней по пять на странице, поэтому видны все.
    # Номер страницы не проверяется: требования о нём молчат.
    expect(table.guest_names).to_have_text(names(newest_first(left)))
    expect(table.counter).to_have_text(f"Показано 1–{size} из {size}")


# --- Чужие брони ---


@pytest.mark.br("BR-08")
def test_search_finds_foreign_booking_only_for_admin(open_bookings, table_set):
    # Чужая бронь создана последней: у администратора она первая в списке.
    own, everything = table_set.own, [*table_set.own, table_set.foreign]

    open_table(open_bookings(USER), table_set.tag, newest_first(own))
    open_table(open_bookings(ADMIN), table_set.tag, newest_first(everything))


# --- Гонка ответов ---


def test_late_response_does_not_replace_newer_one(table, table_set):
    page = table.page
    first_request = re.compile(r"/api/bookings\?.*status=cancelled")
    held = []
    page.route(first_request, held.append)  # запрос ждёт, пока тест его не отпустит
    confirmed = matching(table_set.own, {"status": "confirmed"})
    table.filter_by({"status": "cancelled"})
    wait_held(page, held)
    table.filter_by({"status": "confirmed"})
    expect_table(table, confirmed)

    [route] = held
    with page.expect_response(first_request) as late:
        route.continue_()

    # Старый ответ дошёл до страницы целиком, и в нём другие брони.
    cancelled = matching(table_set.own, {"status": "cancelled"})
    assert names(late.value.json()["items"]) == names(cancelled)
    # Два кадра: приложение успело бы показать старый ответ.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    expect_table(table, confirmed)


# --- Безопасный вывод ---


@pytest.mark.br("§4")
def test_html_in_name_is_shown_as_text(bookings_page, new_booking, booking_tag):
    data = new_booking(name=f"<b>{booking_tag}</b>")
    form = bookings_page.open_booking_form()

    form.create(data)

    expect(SuccessNotification(bookings_page.page).text).to_contain_text(data["name"])
    expect(bookings_page.row_of(data["email"]).guest_name).to_have_text(data["name"])
    # Если бы разметка сработала, на странице был бы элемент, в котором только метка.
    expect(bookings_page.page.get_by_text(booking_tag, exact=True)).to_have_count(0)
