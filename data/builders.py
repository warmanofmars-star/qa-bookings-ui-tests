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
    if room is None:
        room = next(_next_room)
    [slot] = free_slots([room], nights)
    return slot


def free_slots(rooms, nights=2):
    """Несколько номеров, свободных на одни и те же даты: по одному слоту на номер.

    Берётся первое окно, которое не выдано ни одному из номеров. Более ранние окна,
    свободные только у части номеров, пропадают: выдавать их позже нельзя.
    """
    assert nights < WINDOW_DAYS, f"{nights} ночей не помещаются в окно {WINDOW_DAYS} дня"
    for room in rooms:
        category_of(room)  # несуществующий номер — ошибка теста

    window = max(_used_windows[room] for room in rooms)
    assert window < MAX_WINDOWS, f"У номеров {list(rooms)} закончились общие свободные окна"
    for room in rooms:
        _used_windows[room] = window + 1

    check_in = (BASE_DATE + timedelta(days=window * WINDOW_DAYS)).isoformat()
    check_out = shift_date(check_in, nights)
    return [{"roomNumber": room, "checkIn": check_in, "checkOut": check_out} for room in rooms]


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
