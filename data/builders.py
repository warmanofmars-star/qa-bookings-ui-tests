"""Тестовые данные брони и нового пользователя.

Активные брони одного номера не могут пересекаться (BR-04), поэтому каждому тесту нужны
свои номер и даты. У каждого номера есть окна по 32 дня, идущие подряд от базовой даты.
Окно выдаётся один раз за прогон: внутри него тест ставит любые брони и никому не мешает.

При параллельном запуске базовая дата у всех процессов одна, а окна разные, причём сразу
во всех номерах: процесс 0 берёт окна 0–7, процесс 1 — окна 8–15 и так далее.
"""

import os
import random
import uuid
from collections import Counter
from datetime import date, timedelta

from config import PROCESS, PROCESSES
from data.rooms import STANDARD, category_of
from db.users_db import TEST_DOMAIN

WINDOW_DAYS = 32  # больше максимума в 30 ночей
# Бронируем в днях 400–2000 от сегодня: более поздние даты использует tests/demos/demo_flex.py.
FIRST_DAY, LAST_DAY = 400, 2000
# Сколько окон у процесса в каждом номере. Расчёт — docs/development.md, «Окна дат».
MAX_WINDOWS = 31 if PROCESSES == 1 else 8
MAX_PROCESSES = (LAST_DAY - FIRST_DAY) // (WINDOW_DAYS * 8)  # 6
_LAST_BASE_DAY = min(1000, LAST_DAY - PROCESSES * MAX_WINDOWS * WINDOW_DAYS)
assert _LAST_BASE_DAY >= FIRST_DAY, f"Окон дат хватает не больше чем на {MAX_PROCESSES} процессов"
# Случайная база: брони разных прогонов почти никогда не встречаются.
# Имя прогона у всех его процессов одно, поэтому и база одна. Без -n имени нет (None).
_random = random.Random(os.getenv("PYTEST_XDIST_TESTRUNUID"))
BASE_DATE = date.today() + timedelta(days=_random.randint(FIRST_DAY, _LAST_BASE_DAY))

# Заняты набором для таблицы (data/table_set.py), другим тестам не выдаются.
TABLE_ROOMS = (36, 41)

_used_windows = Counter()  # номер комнаты → сколько окон уже выдано


def free_slot(nights=2, room=None, category=STANDARD):
    """Свободные номер и даты. Без room — номер категории, у которого выдано меньше всего окон.

    nights=0, 31 или меньше нуля дают неверный период для проверки отказа.
    """
    if room is None:
        rooms = [number for number in category.rooms if number not in TABLE_ROOMS]
        room = min(rooms, key=lambda number: _used_windows[number])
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

    days = (PROCESS * MAX_WINDOWS + window) * WINDOW_DAYS
    check_in = (BASE_DATE + timedelta(days=days)).isoformat()
    check_out = shift_date(check_in, nights)
    return [{"roomNumber": room, "checkIn": check_in, "checkOut": check_out} for room in rooms]


def own_rooms(rooms):
    """Из этих номеров — только те, что достались процессу: номера делятся между ними поровну.

    Нужно для броней на сегодня: окна дат здесь не помогают, день у всех процессов один.
    """
    return [room for room in rooms if room % PROCESSES == PROCESS]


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


def user_data(**changes):
    """Правильные данные для регистрации; changes заменяют отдельные поля.

    По домену и метке в e-mail уборка узнаёт пользователя из теста (db/users_db.py).
    """
    email = f"reg-{uuid.uuid4().hex[:10]}@{TEST_DOMAIN}"
    return {"name": "New Guest", "email": email, "password": "Secret123!", **changes}
