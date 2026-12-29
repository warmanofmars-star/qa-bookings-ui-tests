"""Маскировка секретов (tests/masking.py) и проверка результатов (ci/scan_report_secrets.py)."""

import json
import time
from pprint import pformat

import pytest

import masking
from ci.scan_report_secrets import PNG, main
from config import ADMIN, USER
from masking import find_secrets, mask, remember

# Не настоящий токен: части собраны здесь, подпись — просто слово.
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJzZWxmdGVzdCJ9.not-a-real-signature"
STATE = {
    "cookies": [],
    "origins": [{"origin": "http://a", "localStorage": [{"name": "key", "value": "opaque-1"}]}],
}

# id: (текст, секрет, вид секрета, что должно остаться)
SECRETS = {
    "header": ("Authorization: Bearer opaque-1", "opaque-1", "Authorization", "Authorization: ***"),
    "header_in_dict": ("{'authorization': 'opaque-1'}", "opaque-1", "Authorization", "'***'}"),
    "bearer": ("sent Bearer abcdefgh-12345678", "abcdefgh", "Authorization", "sent Bearer ***"),
    "jwt": (f"token {JWT} is rejected", JWT, "JWT", "token *** is rejected"),
    "jwt_cut_by_pytest": (f"'{JWT[:30]}...{JWT[-9:]}'", JWT[-9:], "JWT", "'***'"),
    "token_field": ('{"accessToken":"opaque-1"}', "opaque-1", "token", '{"accessToken":"***"}'),
    "password_field": ("{'password': 'pass-1', 'a': 1}", "pass-1", "password", "'a': 1"),
    "password_in_json_string": (r'"{\"password\":\"pass-1\"}"', "pass-1", "password", "***"),
    "password_cut_by_pytest": ("{'password': 'pass-1...", "pass-1", "password", "'***"),
    "saved_login": (f"state = {STATE}", "opaque-1", "saved login", "'cookies': []"),
    "url": ("mongodb://root:pass-1@localhost", "pass-1", "URL credentials", "@localhost"),
    "user_password": (f'fill("{USER["password"]}")', USER["password"], "known password", "***"),
    "admin_password": (f"got {ADMIN['password']}", ADMIN["password"], "known password", "got ***"),
}

# Сохранённый вход в несколько строк: (текст, что должно остаться).
FULL_DIFF = """\
  Full diff:
    {
  +     'name': 'A',
  -     'origins': [
  -         {
  -             'localStorage': [
  -                 {
  -                     'name': 'key',
  -                     'value': 'opaque-1',
  -                 },
  -             ],
  -         },
  -     ],
        'last': 1,
    }"""
FULL_DIFF_MASKED = """\
  Full diff:
    {
  +     'name': 'A',
  -     'origins': ***
  -     ],
        'last': 1,
    }"""
MIXED_DIFF = """\
        'cookies': [
  -         {
  +     ],
  +     'name': 'A',
  -             'value': 'opaque-1',
  ?                       ^^^^^^^^
  -         },
  -     ],
        'last': 1,"""
MULTILINE = {
    "diff": (FULL_DIFF, FULL_DIFF_MASKED),
    "diff_in_traceback": (
        "\n".join(f"E     {line}" for line in FULL_DIFF.split("\n")),
        "\n".join(f"E     {line}" for line in FULL_DIFF_MASKED.split("\n")),
    ),
    "windows_lines": (FULL_DIFF.replace("\n", "\r\n"), "'name': 'A',\r\n"),
    "both_sides_mixed": (
        MIXED_DIFF,
        "        'cookies': ***\n  +     ],\n  +     'name': 'A',\n  -     ],\n        'last': 1,",
    ),
    "cut_after_secret": (
        FULL_DIFF.partition("',\n  -                 }")[0]
        + "...\n  \n  ...Full output truncated (7 lines hidden), use '-vv' to show",
        "'origins': ***\n  \n  ...Full output truncated (7 lines hidden)",
    ),
    "cut_and_next_error": (
        FULL_DIFF.partition(",\n  -                 }")[0] + "\n\ntest_a.py:5: AssertionError",
        "'origins': ***\n\ntest_a.py:5: AssertionError",
    ),
    "cut_in_the_middle": (
        "assert {'origins': [...opaque-1'}]}]} == {}\n  Left contains 1 more item:",
        "assert {'origins': ***\n  Left contains 1 more item:",
    ),
    "json": (json.dumps(STATE | {"last": 1}, indent=2), '"origins": ***\n  ],\n  "last": 1\n}'),
    "json_list_on_next_line": ('{\n  "cookies":\n  [\n    "opaque-1"\n  ]\n}', "\n}"),
    "pformat": (f"state = {pformat(STATE, width=30)}\nuser = 1", "***\nuser = 1"),
    "source_code": (
        '>   state = {"localStorage": [\n        # вход\n        {"value": "opaque-1"},\n'
        "    ]}\n    open_page(state)",
        '"localStorage": ***\n    ]}\n    open_page(state)',
    ),
}
SECRETS |= {
    f"saved_login_{name}": (text, "opaque-1", "saved login", kept)
    for name, (text, kept) in MULTILINE.items()
}


@pytest.mark.parametrize(("text", "secret", "kind", "kept"), SECRETS.values(), ids=SECRETS)
def test_secret_is_masked_and_found(text, secret, kind, kept):
    masked = mask(text)

    assert secret not in masked
    assert kept in masked
    assert kind in find_secrets(text)
    assert find_secrets(masked) == []
    assert mask(masked) == masked


@pytest.mark.parametrize(
    "text",
    [
        "Request validation failed • password: must be 8-64 characters",
        "Email or password is incorrect",
        'locator("input[type=password]")',
        "Bearer token is required",
        '{"cookies": [], "origins": []}',
        "E     - 'cookies': [],\nE     ?             ^\nE     +     'name': 'A',",
        "Таблица cookies: [\n    'a',\n]",
        "http://localhost:8091/api/bookings?page=1",
        "Вход не проверен из-за сбоя, а сообщения об этом нет",
    ],
)
def test_ordinary_text_is_not_changed(text):
    assert mask(text) == text
    assert find_secrets(text) == []


@pytest.mark.parametrize(
    "part",
    [
        FULL_DIFF + "\n",
        "  -     'cookies': [\n",
        "'cookies': [{'value': '",
        "'cookies': [], ",
        "'cookies':",
        "-    ",
        "\n",
        "[",
        "'",
        "обычный текст ",
    ],
)
def test_big_text_does_not_hang(part):
    text = part * (1_000_000 // len(part))
    start = time.perf_counter()
    mask(text)
    assert time.perf_counter() - start < 10  # обычно меньше секунды, запас — на медленный CI


def test_remembered_password_is_masked_without_field_name(monkeypatch):
    monkeypatch.setattr(masking, "_known", set())
    remember("Runtime-pass-1")
    remember("Runtime-pass-1-long")

    assert mask("got Runtime-pass-1-long and Runtime-pass-1!") == "got *** and ***!"


# --- Проверка результатов ---


def write_result(folder, **fields):
    (folder / "1-result.json").write_text(json.dumps(fields), encoding="utf-8")


def test_clean_results_give_0(tmp_path, capsys):
    write_result(tmp_path, message=mask(f"Authorization: Bearer {JWT}"))
    (tmp_path / "1-attachment.png").write_bytes(PNG + bytes(range(256)))

    assert main([str(tmp_path)]) == 0
    assert "2 file(s) scanned, 0 finding(s)" in capsys.readouterr().out


@pytest.mark.parametrize("place", ["message", "attachment"])
@pytest.mark.parametrize(("text", "secret", "kind", "kept"), SECRETS.values(), ids=SECRETS)
def test_secret_gives_1_and_is_not_printed(tmp_path, capsys, text, secret, kind, kept, place):
    if place == "message":
        file = "1-result.json"
        write_result(tmp_path, steps=[{"statusDetails": {"message": text}}])
    else:
        file = "1-attachment.txt"
        (tmp_path / file).write_text(text, encoding="utf-8")

    assert main([str(tmp_path)]) == 1

    output = capsys.readouterr().out
    assert f"{file}: {kind}" in output
    assert secret not in output


@pytest.mark.parametrize("masked", [False, True], ids=["not_masked", "only_first_line_masked"])
def test_multiline_saved_login_gives_1(tmp_path, capsys, masked):
    """Так вход выглядит в полном diff pytest; скрыть только первую строку недостаточно."""
    text = FULL_DIFF.replace("'localStorage': [", "'localStorage': ***") if masked else FULL_DIFF
    text = text.replace("'origins'", "'other'")
    write_result(tmp_path, statusDetails={"message": text})

    assert main([str(tmp_path)]) == 1
    assert "1-result.json: saved login" in capsys.readouterr().out

    write_result(tmp_path, statusDetails={"message": mask(text)})
    assert main([str(tmp_path)]) == 0


def test_secret_parameter_of_step_gives_1(tmp_path):
    write_result(tmp_path, parameters=[{"name": "password", "value": "pass-1"}])
    assert main([str(tmp_path)]) == 1


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("trace.zip", b"PK"),
        ("page.html", b"<html>"),
        ("fake.png", b"text"),
        ("token.png", PNG + JWT.encode()),
        ("broken-result.json", b"{"),
    ],
)
def test_wrong_file_gives_1(tmp_path, name, data):
    (tmp_path / name).write_bytes(data)
    assert main([str(tmp_path)]) == 1


def test_missing_or_empty_folder_gives_2(tmp_path):
    assert main([str(tmp_path)]) == 2
    assert main([str(tmp_path / "missing")]) == 2
