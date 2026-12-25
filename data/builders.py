"""Тестовые данные брони.

Активные брони одного номера не могут пересекаться (BR-04), поэтому каждому тесту нужны
свои номер и даты. У каждого номера есть окна по 32 дня, идущие подряд от базовой даты.
Окно выдаётся один раз за прогон: внутри него тест ставит любые брони и никому не мешает.
"""

import random
from collections import Counter
from datetime import date, timedelta
from itertools import cycle

from data.rooms import STANDARD, category_of

WINDOW_DAYS = 32  # больше максимума в 30 ночей
# База — не дальше 1500 дней, 15 окон — ещё 480: дальше 2000 дней не бронируем,
# те даты использует tests/demos/demo_flex.py.
MAX_WINDOWS = 15
# Случайная база: брони разных прогонов почти никогда не встречаются.
BASE_DATE = date.today() + timedelta(days=random.randint(400, 1500))

_used_windows = Counter()  # номер комнаты → сколько окон уже выдано
_next_room = cycle(STANDARD.rooms)


def free_slot(nights=2, room=None):
    """Свободные номер и даты. Без room номера идут по кругу 1–30.

    nights=0, 31 или меньше нуля дают неверный период для проверки отказа.
    """
    assert nights < WINDOW_DAYS, f"{nights} ночей не помещаются в окно {WINDOW_DAYS} дня"
    if room is None:
        room = next(_next_room)
    category_of(room)  # несуществующий номер — ошибка теста

    window = _used_windows[room]
    assert window < MAX_WINDOWS, f"У номера {room} закончились свободные окна"
    _used_windows[room] += 1

    check_in = (BASE_DATE + timedelta(days=window * WINDOW_DAYS)).isoformat()
    return {
        "roomNumber": room,
        "checkIn": check_in,
        "checkOut": shift_date(check_in, nights),
    }


def shift_date(iso_date, days):
    """Дата YYYY-MM-DD, сдвинутая на days дней."""
    return (date.fromisoformat(iso_date) + timedelta(days=days)).isoformat()


def nights_between(check_in, check_out):
    return (date.fromisoformat(check_out) - date.fromisoformat(check_in)).days


def booking_data(tag, slot=None, **changes):
    """Правильные данные брони; changes заменяют отдельные поля.

    Метка теста есть и в name, и в email. Если тест меняет одно из них,
    уборка найдёт бронь по второму.
    """
    return {
        "name": f"Guest {tag}",
        "email": f"{tag}@autotest.qa",
        **(slot or free_slot()),
        "guests": 1,
        "notes": "",
        **changes,
    }
