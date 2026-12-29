"""Проверка выбора стенда: STAND, BASE_URL, MONGO_URL, MONGO_DB. Сам стенд не нужен.

Настройки читаются при импорте config, поэтому каждая проверка — отдельный процесс.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
VARIABLES = ("STAND", "BASE_URL", "MONGO_URL", "MONGO_DB")

MAIN = ["http://localhost:8091", "mongodb://localhost:27028", "qa_bookings_ui"]
RC = ["http://localhost:8092", "mongodb://localhost:27029", "qa_bookings_ui_rc"]
OTHER = {"BASE_URL": "http://other:1", "MONGO_URL": "mongodb://other:2", "MONGO_DB": "other"}

PRINT_CONFIG = "import config as c; print(c.BASE_URL, c.MONGO_URL, c.MONGO_DB)"
# Скрипт сначала читает адрес, потом с тем же окружением запускает тесты.
PRINT_PRE_PUSH = f"""
import subprocess, sys
sys.path.insert(0, "scripts")
import pre_push_tests
print(pre_push_tests.load_base_url(), flush=True)
subprocess.run([sys.executable, "-c", "{PRINT_CONFIG}"], check=True)
"""


def run_python(*args, **variables):
    """Запустить Python из корня проекта только с этими настройками стенда."""
    env = {name: value for name, value in os.environ.items() if name not in VARIABLES}
    env |= {"PYTHONUTF8": "1", **variables}
    return subprocess.run(
        [sys.executable, *args], cwd=ROOT, env=env, capture_output=True, encoding="utf-8"
    )


@pytest.mark.parametrize(
    ("variables", "expected"),
    [
        pytest.param({}, MAIN, id="default"),
        pytest.param({"STAND": ""}, MAIN, id="empty"),
        pytest.param({"STAND": "main"}, MAIN, id="main"),
        pytest.param({"STAND": "rc"}, RC, id="rc"),
        pytest.param(OTHER, list(OTHER.values()), id="own_address"),
        pytest.param({"STAND": "rc", **OTHER}, list(OTHER.values()), id="own_address_over_rc"),
        pytest.param({"STAND": "rc", "MONGO_DB": "other"}, [*RC[:2], "other"], id="only_db"),
    ],
)
def test_stand_sets_app_and_database(variables, expected):
    result = run_python("-c", PRINT_CONFIG, **variables)

    assert result.stdout.split() == expected, result.stderr


@pytest.mark.parametrize("options", [[], ["-n", "2"]], ids=["without_n", "with_n"])
def test_unknown_stand_stops_run(options):
    result = run_python("-m", "pytest", "tests/test_smoke.py", *options, STAND="prod")

    assert result.returncode != 0
    assert result.stderr.strip() == ("STAND=prod: такого стенда нет. Возможные значения: main, rc")
    assert "test_smoke" not in result.stdout


@pytest.mark.parametrize(
    ("variables", "address"),
    [
        pytest.param({}, MAIN[0], id="main"),
        pytest.param({"STAND": "rc"}, RC[0], id="rc"),
        pytest.param({"STAND": "rc", **OTHER}, OTHER["BASE_URL"], id="own_address"),
    ],
)
def test_run_header_shows_address(variables, address):
    result = run_python("-m", "pytest", "tests/test_smoke.py", "--collect-only", **variables)

    assert result.returncode == 0, result.stderr
    assert f"stand: {address}, database " in result.stdout


def test_pre_push_always_uses_main_stand():
    result = run_python("-c", PRINT_PRE_PUSH, STAND="rc", **OTHER)

    assert result.stdout.split() == [MAIN[0], *MAIN], result.stderr


def test_rc_settings_match_compose_values():
    lines = (ROOT / "env" / "rc.env").read_text(encoding="utf-8").splitlines()
    values = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))

    assert values == {
        "COMPOSE_PROJECT_NAME": "qa-bookings-ui-rc",
        "APP_TAG": "3.1.0-rc",
        "UI_PORT": RC[0].rpartition(":")[2],
        "UI_MONGO_PORT": RC[1].rpartition(":")[2],
        "UI_DB": RC[2],
    }
