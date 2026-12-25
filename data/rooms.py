"""Номера гостиницы: категории, вместимость и цены из REQUIREMENTS.md, §3.

Из приложения эти значения не берём: иначе тест сравнивал бы приложение с самим собой.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    name: str
    rooms: range
    capacity: int  # гостей, не больше
    price_per_night: int  # $ за ночь


STANDARD = Category("standard", range(1, 31), capacity=2, price_per_night=80)
DELUXE = Category("deluxe", range(31, 46), capacity=3, price_per_night=140)
SUITE = Category("suite", range(46, 51), capacity=4, price_per_night=260)

ALL_ROOMS = range(1, 51)


def category_of(room_number):
    for category in (STANDARD, DELUXE, SUITE):
        if room_number in category.rooms:
            return category
    raise ValueError(f"Номера {room_number} нет в гостинице: по §3 есть только 1–50")


def expected_price(room_number, nights):
    """BR-05: сумма = число ночей × цена за ночь."""
    return nights * category_of(room_number).price_per_night
