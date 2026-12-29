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


# (вид секрета, шаблон, замена). Сначала поля с именем, потом значения.
RULES = [
    # Состояние входа браузера (storage_state): маскируется целиком, а не только токен.
    (
        "saved login",
        re.compile(r"(\\*[\"'](?:localStorage|cookies)\\*[\"']\s*:\s*)\[(?!\s*\])[^\n]*"),
        rf"\g<1>{MASK}",
    ),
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
