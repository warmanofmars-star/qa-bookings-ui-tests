"""Набор броней для проверки таблицы: поиск, фильтры, сортировка, страницы."""

from data.builders import booking_data, free_slot, shift_date

# Имена, суммы и даты заезда не повторяются, поэтому порядок строк всегда однозначный.
# Сдвиг — на сколько дней заезд позже начала окна: у всех разный, даты не совпадут.
# Номера 36 и 41 (TABLE_ROOMS) другие тесты не берут, поэтому их окна всегда идут с первого:
# на этом держится проверка всех фильтров вместе.
_OWN = [
    # имя, номер, ночей, сдвиг заезда, статус
    ("Helen", 47, 4, 18, "confirmed"),
    ("Ivan", 36, 5, 20, "pending"),
    ("Gleb", 11, 11, 4, "cancelled"),
    ("Walter", 41, 6, 1, "cancelled"),
    ("Alice", 12, 3, 21, "pending"),
    ("Bogdan", 36, 1, 3, "pending"),
    ("Carl", 48, 2, 7, "pending"),
    ("Nina", 13, 1, 6, "confirmed"),
    ("Roman", 36, 7, 11, "confirmed"),
    ("Kevan", 41, 8, 14, "pending"),
    ("Yuri", 47, 6, 0, "cancelled"),
    ("Tom", 14, 8, 10, "pending"),
    ("Eva", 15, 2, 19, "cancelled"),
    ("Peter", 36, 2, 17, "pending"),
    ("Dora", 49, 1, 22, "confirmed"),
    ("Victor", 16, 9, 12, "confirmed"),
    ("Stepan", 36, 9, 5, "pending"),
    ("Fiona", 48, 3, 13, "pending"),
    ("Lena", 17, 4, 8, "pending"),
    ("Milan", 36, 3, 9, "pending"),
    ("Oscar", 18, 6, 16, "confirmed"),
    ("Zoe", 49, 5, 2, "confirmed"),
    ("Uma", 19, 5, 15, "cancelled"),
]
_FOREIGN = ("Xavier", 20, 7, 23, "pending")


def _booking(tag, name, room, nights, shift, status):
    slot = free_slot(nights=shift + nights, room=room)
    slot["checkIn"] = shift_date(slot["checkIn"], shift)
    return booking_data(tag, slot, name=f"{name} {tag}"), status


def own_bookings(tag):
    """Брони USER в порядке создания: пары «данные, статус»."""
    return [_booking(tag, *values) for values in _OWN]


def foreign_booking(tag):
    """Бронь другого пользователя с той же меткой."""
    return _booking(tag, *_FOREIGN)
