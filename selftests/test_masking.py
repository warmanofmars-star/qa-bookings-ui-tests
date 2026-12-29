"""Маскировка секретов (tests/masking.py) и проверка результатов (ci/scan_report_secrets.py)."""

import json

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
        "http://localhost:8091/api/bookings?page=1",
        "Вход не проверен из-за сбоя, а сообщения об этом нет",
    ],
)
def test_ordinary_text_is_not_changed(text):
    assert mask(text) == text
    assert find_secrets(text) == []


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
