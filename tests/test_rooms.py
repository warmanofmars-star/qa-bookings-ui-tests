"""Меню разделов и раздел «Номера»: список, поиск свободных, бронь из карточки.

Ожидаемые номера, вместимость и цены считаются по data/rooms.py. Полные матрицы
пересечений и фильтров — в проекте qa-bookings-api-tests.
"""

import re

import pytest
from playwright.sync_api import expect

from checks import expect_row, money, screen_date, submit_for_rejection
from config import OTHER_USER, USER
from data.builders import free_slot, free_slots, nights_between, shift_date
from data.rooms import ALL_ROOMS, DELUXE, STANDARD, SUITE, category_of, expected_price
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.notification import ErrorNotification
from pages.rooms_page import RoomsPage

SECTIONS = ["Бронирования", "Номера", "Статистика", "Отчёты"]


@pytest.fixture
def rooms_page(booking_tag, user_page):
    """Открытый раздел «Номера», вошёл обычный пользователь.

    booking_tag стоит первым, чтобы уборка шла после закрытия страницы.
    """
    return open_rooms(user_page)


def open_rooms(page):
    Header(page).open_section("Номера")
    rooms_page = RoomsPage(page)
    # Раздел загружает полный список. Если искать раньше, список заменит результат поиска.
    # Данные карточек здесь не проверяем: ошибка в них не должна ронять все тесты раздела.
    expect(rooms_page.summary).to_contain_text("Всего номеров")
    return rooms_page


def dates_of(slot):
    return {name: slot[name] for name in ("checkIn", "checkOut")}


def suitable_rooms(guests=1, category=None):
    """Номера, которые по §3 подходят по вместимости и категории."""
    return [
        room
        for room in ALL_ROOMS
        if category_of(room).capacity >= guests and category in (None, category_of(room).name)
    ]


def rooms_except(room):
    return [number for number in ALL_ROOMS if number != room]


def expect_section(page, name):
    """Открыт только этот раздел, и в меню выделен только его пункт."""
    header = Header(page)
    for section, root in header.sections.items():
        expect(root).to_be_visible(visible=section == name)
    expect(header.active_menu_items).to_have_text([name])


def expect_cards(rooms_page, rooms, prices):
    """Показаны ровно эти номера в этом порядке, на карточках верные данные."""
    categories = [category_of(room) for room in rooms]
    expect(rooms_page.numbers).to_have_text([f"№{room}" for room in rooms])
    expect(rooms_page.categories).to_have_text([category.name for category in categories])
    # Перед вместимостью показан этаж: «Этаж 1 · до 2 гостей». В §3 этажей нет.
    expect(rooms_page.capacities).to_have_text(
        [re.compile(rf"· до {category.capacity} гостей$") for category in categories]
    )
    expect(rooms_page.prices).to_have_text(prices)


def expect_all_rooms(rooms_page):
    """Полный список: все 50 номеров, цена за ночь."""
    expect(rooms_page.summary).to_contain_text(f"Всего номеров: {len(ALL_ROOMS)}.")
    prices = [f"{money(category_of(room).price_per_night)} / ночь" for room in ALL_ROOMS]
    expect_cards(rooms_page, ALL_ROOMS, prices)


def expect_free_rooms(rooms_page, rooms, dates):
    """Результат поиска: сводка, ровно эти номера, цена за весь период (BR-05)."""
    check_in, check_out = dates["checkIn"], dates["checkOut"]
    nights = nights_between(check_in, check_out)
    expect(rooms_page.summary).to_have_text(
        f"Свободно {len(rooms)} номер(ов)"
        f" на {screen_date(check_in)} – {screen_date(check_out)} ({nights} ноч.)"
    )
    prices = [f"{money(expected_price(room, nights))} за период" for room in rooms]
    expect_cards(rooms_page, rooms, prices)


def expect_nothing_free(rooms_page, dates):
    expect_free_rooms(rooms_page, [], dates)
    expect(rooms_page.empty_message).to_have_text("Нет свободных номеров по заданным условиям")


# --- Меню ---


@pytest.mark.parametrize("section", SECTIONS)
def test_menu_opens_section(user_page, section):
    header = Header(user_page)
    expect(header.menu_items).to_have_text(SECTIONS)
    # «Бронирования» открыты сразу после входа, поэтому сначала уходим в другой раздел.
    other = "Номера" if section != "Номера" else "Отчёты"
    header.open_section(other)
    expect_section(user_page, other)

    header.open_section(section)

    expect_section(user_page, section)


# --- Список без дат ---


@pytest.mark.br("BR-01", "§3")
def test_all_rooms_are_listed(user_page):
    Header(user_page).open_section("Номера")

    expect_all_rooms(RoomsPage(user_page))


@pytest.mark.br("§3")
def test_all_rooms_are_shown_again_after_search(rooms_page):
    dates = dates_of(free_slot())
    rooms_page.search({**dates, "category": SUITE.name})
    expect_free_rooms(rooms_page, SUITE.rooms, dates)

    rooms_page.show_all()

    expect_all_rooms(rooms_page)


# --- Поиск свободных и фильтры ---


@pytest.mark.br("BR-02", "BR-05", "§3")
@pytest.mark.parametrize("nights", [1, 30])
def test_search_shows_price_for_whole_stay(rooms_page, nights):
    dates = dates_of(free_slot(nights))

    rooms_page.search(dates)

    expect_free_rooms(rooms_page, ALL_ROOMS, dates)


@pytest.mark.br("BR-03", "§3")
@pytest.mark.parametrize(
    "filters",
    [
        *(pytest.param({"guests": guests}, id=f"{guests}_guests") for guests in (1, 2, 3, 4)),
        *(
            pytest.param({"category": category.name}, id=category.name)
            for category in (STANDARD, DELUXE, SUITE)
        ),
        pytest.param({"guests": 3, "category": DELUXE.name}, id="3_guests_deluxe"),
    ],
)
def test_filters(rooms_page, filters):
    dates = dates_of(free_slot())

    rooms_page.search({**dates, **filters})

    expect_free_rooms(rooms_page, suitable_rooms(**filters), dates)


@pytest.mark.br("BR-03", "§3")
def test_no_rooms_for_impossible_filters(rooms_page):
    dates = dates_of(free_slot())

    rooms_page.search({**dates, "guests": 4, "category": STANDARD.name})

    expect_nothing_free(rooms_page, dates)


# --- Гонка ответов ---


@pytest.mark.parametrize("action", ["new_search", "all_rooms"])
def test_late_search_response_does_not_replace_newer_one(rooms_page, action):
    page = rooms_page.page
    dates = dates_of(free_slot())
    first_request = re.compile(r"/api/rooms/availability\?.*category=suite")
    held = []
    page.route(first_request, held.append)  # запрос ждёт, пока тест его не отпустит
    with page.expect_request(first_request):
        rooms_page.search({**dates, "category": SUITE.name})

    if action == "new_search":
        rooms_page.search({"category": DELUXE.name})
        newer = DELUXE.rooms
        expect_free_rooms(rooms_page, newer, dates)
    else:
        rooms_page.show_all()
        newer = ALL_ROOMS
        expect_all_rooms(rooms_page)

    [route] = held
    # Приложение может само отменить старый запрос, тогда опоздавшего ответа не будет.
    if not route.request.failure:
        with page.expect_event("requestfinished", lambda request: request == route.request):
            route.continue_()
    # Два кадра: приложение успело бы показать старый ответ.
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    expect(rooms_page.numbers, "Поздний ответ заменил новый результат").to_have_text(
        [f"№{room}" for room in newer]
    )


@pytest.mark.br("§2", "§3")
def test_slow_full_list_does_not_replace_search_result(user_page):
    dates = dates_of(free_slot())
    rooms_page = RoomsPage(user_page)
    full_list = "**/api/rooms"
    # Таблица броней тоже запрашивает номера: ждём, пока она загрузится.
    expect(BookingsPage(user_page).counter).to_contain_text("Показано")
    held = []
    user_page.route(full_list, held.append)  # запрос ждёт, пока тест его не отпустит
    with user_page.expect_request(full_list):
        Header(user_page).open_section("Номера")
    rooms_page.search({**dates, "category": SUITE.name})
    expect_free_rooms(rooms_page, SUITE.rooms, dates)

    [route] = held
    # Приложение может само отменить старый запрос, тогда опоздавшего ответа не будет.
    if not route.request.failure:
        with user_page.expect_event("requestfinished", lambda request: request == route.request):
            route.continue_()
    # Два кадра: приложение успело бы показать старый ответ.
    user_page.evaluate(
        "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
    )
    expect(rooms_page.numbers, "Полный список заменил результат поиска").to_have_text(
        [f"№{room}" for room in SUITE.rooms]
    )


# --- Без входа ---


@pytest.mark.br("§2")
def test_anonymous_visitor_sees_rooms(login_page):
    page = login_page.page
    menu_item = Header(page).menu_items.filter(has_text="Номера")
    # Приложение загрузилось: виден первый экран, каким бы он ни был.
    expect(login_page.form.or_(menu_item).filter(visible=True).first).to_be_visible()

    expect(menu_item, "Без входа нет пункта меню «Номера»").to_be_visible()

    rooms_page = open_rooms(page)
    expect_all_rooms(rooms_page)
    dates = dates_of(free_slot())
    rooms_page.search(dates)
    expect_free_rooms(rooms_page, ALL_ROOMS, dates)


# --- Занятые номера ---


@pytest.mark.br("BR-04")
@pytest.mark.parametrize("status", ["pending", "confirmed"])
def test_booked_room_is_not_shown(rooms_page, create_booking, status):
    booking = create_booking(USER, status)

    rooms_page.search(dates_of(booking))

    expect_free_rooms(rooms_page, rooms_except(booking["roomNumber"]), booking)


@pytest.mark.br("BR-04")
def test_room_with_cancelled_booking_is_shown(rooms_page, create_booking):
    booking = create_booking(USER, "cancelled")

    rooms_page.search(dates_of(booking))

    expect_free_rooms(rooms_page, ALL_ROOMS, booking)


@pytest.mark.br("BR-04", "BR-08")
def test_room_booked_by_another_user_is_not_shown(rooms_page, create_booking, api_as):
    booking = create_booking(OTHER_USER)
    # Самой брони пользователь не видит, но номер для него занят.
    assert booking["id"] not in [item["id"] for item in api_as(USER).last_bookings()]

    rooms_page.search(dates_of(booking))

    expect_free_rooms(rooms_page, rooms_except(booking["roomNumber"]), booking)


# Дни — от начала окна. Бронь занимает дни с 5 по 9: выезд на девятый день.
@pytest.mark.br("BR-04")
@pytest.mark.parametrize(
    "first_day,last_day,is_free",
    [(3, 6, False), (8, 11, False), (9, 11, True), (3, 5, True)],
    ids=[
        "overlaps_start",
        "overlaps_end",
        "check_in_on_check_out_day",
        "check_out_on_check_in_day",
    ],
)
def test_search_near_booking(rooms_page, create_booking, first_day, last_day, is_free):
    slot = free_slot()
    start, room = slot["checkIn"], slot["roomNumber"]
    create_booking(
        USER, slot={**slot, "checkIn": shift_date(start, 5), "checkOut": shift_date(start, 9)}
    )
    dates = {"checkIn": shift_date(start, first_day), "checkOut": shift_date(start, last_day)}

    rooms_page.search(dates)

    expect_free_rooms(rooms_page, ALL_ROOMS if is_free else rooms_except(room), dates)


@pytest.mark.br("BR-04")
def test_no_rooms_when_whole_category_is_booked(rooms_page, create_booking):
    slots = free_slots(SUITE.rooms)
    for slot in slots:
        create_booking(OTHER_USER, slot=slot)
    dates = dates_of(slots[0])

    rooms_page.search({**dates, "category": SUITE.name})

    expect_nothing_free(rooms_page, dates)


# --- Ошибки поиска ---


def expect_search_error(rooms_page, fields):
    """Ошибка с кодом, в которой из дат названы ровно эти поля."""
    error = ErrorNotification(rooms_page.page)
    expect(error.code).to_have_text("400 VALIDATION_ERROR")
    for field in ("checkIn", "checkOut"):
        if field in fields:
            expect(error.text).to_contain_text(f"• {field}:")
        else:
            expect(error.text).not_to_contain_text(f"• {field}:")


@pytest.mark.br("BR-02", "BR-11")
def test_search_without_dates_is_rejected(rooms_page):
    rooms_page.search({"checkIn": "", "checkOut": ""})

    expect_search_error(rooms_page, ["checkIn", "checkOut"])


@pytest.mark.br("BR-02", "BR-11")
@pytest.mark.parametrize(
    "nights", [0, 31, -1], ids=["0_nights", "31_nights", "check_out_before_check_in"]
)
def test_search_for_wrong_period_is_rejected(rooms_page, nights):
    rooms_page.search(dates_of(free_slot(nights)))

    expect_search_error(rooms_page, ["checkOut"])


@pytest.mark.br("BR-02", "BR-11")
def test_search_from_yesterday_is_rejected(rooms_page, api_as):
    today = api_as(USER).server_today()

    rooms_page.search({"checkIn": shift_date(today, -1), "checkOut": shift_date(today, 1)})

    expect_search_error(rooms_page, ["checkIn"])


# --- Бронь из карточки ---


@pytest.mark.br("BR-05", "§3", "§4")
def test_booking_from_card_after_search(rooms_page, new_booking, saved_bookings):
    data = new_booking(free_slot(nights=3, room=33), guests=3)
    price = money(expected_price(33, nights=3))
    rooms_page.search({**dates_of(data), "guests": 3})
    card = rooms_page.card_of(33)
    expect(card.price).to_have_text(f"{price} за период")

    form = card.book()

    expect(form.window).to_be_visible()
    for field in ("roomNumber", "checkIn", "checkOut", "guests"):
        expect(form.fields[field]).to_have_value(str(data[field]))
    expect(form.price).to_have_text(price)

    form.create({"name": data["name"], "email": data["email"]})

    expect(form.window).to_be_hidden()
    expect_section(rooms_page.page, "Бронирования")
    row = BookingsPage(rooms_page.page).row_of(data["email"])
    expect_row(row, {**data, "status": "pending"})
    [saved] = saved_bookings()
    total = expected_price(33, nights=3)
    assert saved.items() >= {**data, "nights": 3, "totalPrice": total, "status": "pending"}.items()


@pytest.mark.br("§3")
def test_form_without_search_has_room_from_card(rooms_page):
    form = rooms_page.card_of(33).book()

    expect(form.window).to_be_visible()
    expect(form.fields["roomNumber"]).to_have_value("33")


def test_closed_form_creates_nothing(rooms_page, new_booking, saved_bookings):
    data = new_booking()
    rooms_page.search(dates_of(data))
    expect_free_rooms(rooms_page, ALL_ROOMS, data)
    form = rooms_page.card_of(data["roomNumber"]).book()
    form.fill(data)

    form.cancel()

    expect(form.window).to_be_hidden()
    expect_section(rooms_page.page, "Номера")
    assert saved_bookings() == []


@pytest.mark.br("BR-04")
def test_room_booked_from_card_is_not_free_anymore(rooms_page, new_booking):
    data = new_booking()
    rooms_page.search(dates_of(data))
    expect_free_rooms(rooms_page, ALL_ROOMS, data)
    form = rooms_page.card_of(data["roomNumber"]).book()
    form.create({"name": data["name"], "email": data["email"]})
    expect(form.window).to_be_hidden()
    expect_section(rooms_page.page, "Бронирования")

    open_rooms(rooms_page.page).search(dates_of(data))

    expect_free_rooms(rooms_page, rooms_except(data["roomNumber"]), data)


@pytest.mark.br("BR-04", "BR-11")
def test_room_taken_after_search_cannot_be_booked(
    rooms_page, new_booking, create_booking, saved_bookings
):
    data = new_booking()
    rooms_page.search(dates_of(data))
    expect_free_rooms(rooms_page, ALL_ROOMS, data)
    other = create_booking(OTHER_USER, slot={**dates_of(data), "roomNumber": data["roomNumber"]})

    form = rooms_page.card_of(data["roomNumber"]).book()
    form.fill({"name": data["name"], "email": data["email"]})
    submit_for_rejection(form, saved_bookings, before=[other])

    expect(form.error).to_contain_text(f"Room {data['roomNumber']} is already booked")
