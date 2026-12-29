"""Проверки, общие для нескольких файлов с тестами."""

import re

from playwright.sync_api import expect

from data.builders import nights_between
from data.rooms import category_of, expected_price
from pages.header import Header
from pages.login_page import LoginPage

HIGHLIGHTED = re.compile(r"\binvalid\b")

# BR-06, BR-07: действия, допустимые для брони в этом статусе.
# «Подтвердить» у user — допущение: docs/COVERAGE.md, Open questions.
ROW_ACTIONS = {
    "pending": ["Изменить", "Подтвердить", "Отменить"],
    "confirmed": ["Изменить", "Отменить"],
    "cancelled": [],
}


def money(amount):
    return f"${amount:,}"


def screen_date(iso_date):
    """2030-06-10 → 10.06.2030, как в таблице."""
    year, month, day = iso_date.split("-")
    return f"{day}.{month}.{year}"


def expect_row(row, booking):
    """В строке таблицы ровно эти данные, цена посчитана по требованиям."""
    nights = nights_between(booking["checkIn"], booking["checkOut"])
    total = money(expected_price(booking["roomNumber"], nights))
    expect(row.guest_name).to_have_text(booking["name"])
    expect(row.guest_email).to_have_text(booking["email"])
    expect(row.room).to_have_text(str(booking["roomNumber"]))
    expect(row.category).to_have_text(category_of(booking["roomNumber"]).name)
    expect(row.check_in).to_have_text(screen_date(booking["checkIn"]))
    expect(row.check_out).to_have_text(screen_date(booking["checkOut"]))
    expect(row.guests).to_have_text(str(booking["guests"]))
    expect(row.total).to_have_text(f"{total} {nights} ноч.", use_inner_text=True)
    expect(row.status).to_have_text(booking["status"])


def expect_status_and_actions(row, status, is_admin=False):
    """Статус в строке и точный набор кнопок для него. «Удалить» есть только у admin (BR-09)."""
    expect(row.status).to_have_text(status)
    expect(row.actions).to_have_text(ROW_ACTIONS[status] + (["Удалить"] if is_admin else []))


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


def expect_clear_error(message):
    """Сообщение об ошибке видно, в нём есть слова, а не технический мусор.

    Сам текст требования не задают: docs/COVERAGE.md, Open questions.
    """
    expect(message).to_be_visible()
    expect(message).to_have_text(re.compile(r"[A-Za-zА-Яа-яЁё]{3}"))
    expect(message).not_to_have_text(re.compile(r"undefined|\bnull\b|\[object|</?\w+>"))


def expect_logged_out(page):
    """Показан вход, а шапка пользователя и его разделы скрыты.

    «Номера» не проверяются: по §2 они доступны и без входа.
    """
    header = Header(page)
    expect(LoginPage(page).form).to_be_visible()
    expect(header.user_block).to_be_hidden()
    for section in ("Бронирования", "Статистика", "Отчёты"):
        expect(header.menu_items.filter(has_text=section)).to_be_hidden()
        expect(header.sections[section]).to_be_hidden()
