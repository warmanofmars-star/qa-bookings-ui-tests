"""Маскировка секретов в отчёте Allure и поиск незамаскированных.

mask() заменяет секрет на «***», find_secrets() называет виды секретов, которые остались.
Правила у них одни: то, что пропустит mask(), find_secrets() считает чистым.
Отчёт маскируется при записи на диск (tests/allure_report.py), консоль pytest не меняется.
"""

import re
from urllib.parse import quote

from config import ADMIN, OTHER_USER, USER
from data.builders import user_data

MASK = "***"

_PASSWORD = r"[\w-]{0,30}(?:password|passwd)[\w-]{0,30}"
_TOKEN = r"(?:access|refresh|id)?_?token"
# Значение в кавычках: '…', "…" и \"…\" (JSON внутри строки). Закрывающей кавычки может
# не быть: pytest сокращает длинные значения.
_QUOTED = r"(?P<q>\\*[\"'])(?P<value>(?:(?!(?P=q))(?:\\.|[^\\\n]))+)"


def _key(name):
    """Имя поля: "key": , 'key': , key= , key = ."""
    return rf"(?P<key>\\*[\"']?\b(?:{name})\\*[\"']?\s*(?:==?|:)\s*)"


# Состояние входа браузера (storage_state): маскируется целиком, а не только токен.
# После имени поля — непустой список, конец строки (список ниже) или уже «***»: по нему
# ci/scan_report_secrets.py находит вход, у которого скрыта только первая строка.
_LOGIN = re.compile(
    r"(?m)(?P<key>[\"'](?:localStorage|cookies|origins)\\*[\"']\s*:\s*)(?P<list>\[(?!\s*\]).*|\*\*\*$|$)"
)
# Начало строки в выводе pytest: «E» или «>», отступ, сторона diff.
_LINE = re.compile(r"(?P<indent>[E>]?\s*(?P<side>[-+?]?)\s*)(?P<rest>.*)")
# Продолжение данных: кавычка, скобка, число, константа или комментарий в коде.
# Обычный текст сюда не подходит.
_DATA = re.compile(r"\\*[\"'\[\]{}(),#]|\d|(?:true|false|null|None|True|False)\b")


def _hide_saved_login(text):
    """Скрыть сохранённый вход, в том числе разбитый на строки.

    Его строки — данные с отступом больше, чем у строки с именем поля. Закрывающая скобка
    не нужна: текст бывает обрезан. В diff стороны «-» и «+» перемешаны, у каждой свой отступ.
    """
    if not _LOGIN.search(text):
        return text
    lines = []
    login = {}  # сторона diff: отступ строки, с которой начался вход
    for line in text.split("\n"):
        parts = _LINE.match(line)
        side, indent = parts["side"], len(parts["indent"])
        if side == "?" and login:  # подсказка под строкой diff
            continue
        sides = side if side in ("-", "+") else "-+"
        if _DATA.match(parts["rest"]) and any(indent > login.get(s, indent) for s in sides):
            continue
        for s in sides:
            login.pop(s, None)
        if found := _LOGIN.search(line):
            line = line[: found.end("key")] + MASK
            # Список на следующей строке может быть с тем же отступом, что имя поля.
            login |= dict.fromkeys(sides, indent if found["list"] else indent - 1)
        lines.append(line)
    return "\n".join(lines)


# (вид секрета, шаблон, замена). Сначала поля с именем, потом значения.
RULES = [
    (
        "Authorization",
        re.compile(rf"(?i){_key('(?:proxy-)?authorization')}{_QUOTED}"),
        rf"\g<key>\g<q>{MASK}",
    ),
    (
        "Authorization",
        re.compile(r"(?i)(\b(?:proxy-)?authorization:[ \t]*)(?!\*\*\*)[^\s\"'{\[(<][^\n\"']*"),
        rf"\g<1>{MASK}",
    ),
    ("password", re.compile(f"(?i){_key(_PASSWORD)}{_QUOTED}"), rf"\g<key>\g<q>{MASK}"),
    ("token", re.compile(f"(?i){_key(_TOKEN)}{_QUOTED}"), rf"\g<key>\g<q>{MASK}"),
    # Хвост «...»: pytest вырезает середину длинного токена.
    ("JWT", re.compile(r"eyJ[A-Za-z0-9_-]{5,}(?:\.+[A-Za-z0-9_-]*)*"), MASK),
    ("Authorization", re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]{16,}=*"), rf"\g<1>{MASK}"),
    ("URL credentials", re.compile(r"://(?!\*\*\*@)[^/\s:@\"']+:[^/\s@\"']+@"), f"://{MASK}@"),
]
_SECRET_NAME = re.compile(f"(?i)(?:{_PASSWORD}|{_TOKEN}|(?:proxy-)?authorization)")

MIN_LENGTH = 6  # замена более коротких портила бы обычный текст
_known = set()  # пароли, известные дословно


def remember(value):
    """Запомнить пароль: он маскируется в любом тексте, даже без имени поля рядом."""
    if isinstance(value, str) and len(value) >= MIN_LENGTH:
        _known.update((value, quote(value, safe="")))


for _user in (ADMIN, USER, OTHER_USER, user_data()):
    remember(_user["password"])


def is_secret_name(name):
    """Поле с таким именем — секрет: password, accessToken, authorization."""
    return isinstance(name, str) and _SECRET_NAME.fullmatch(name) is not None


def known_in(text):
    """Известные пароли, которые есть в тексте. Длинные — первыми: один бывает частью другого."""
    return sorted((value for value in _known if value in text), key=len, reverse=True)


def _process(text):
    kinds = set()
    hidden = _hide_saved_login(text)
    if hidden != text:
        kinds.add("saved login")
        text = hidden
    for kind, pattern, replacement in RULES:
        masked = pattern.sub(replacement, text)
        if masked != text:
            kinds.add(kind)
            text = masked
    for value in known_in(text):
        kinds.add("known password")
        text = text.replace(value, MASK)
    return text, kinds


def mask(text):
    """Текст без секретов."""
    return _process(text)[0]


def find_secrets(text):
    """Виды незамаскированных секретов. Сами значения не возвращаются."""
    return sorted(_process(text)[1])
