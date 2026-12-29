"""Отчёт Allure (tests/allure_report.py): без стенда и настоящего браузера.

Каждый тест запускает отдельный pytest с --alluredir и читает файлы результатов.
"""

import json
import re
from pathlib import Path

import pytest

import allure_report
import known_defects
from allure_report import SECTIONS, add_steps, first_sentence
from ci.run_tests import drop_incomplete_allure
from ci.scan_report_secrets import PNG
from ci.scan_report_secrets import main as scan
from config import USER
from data.requirements import RULES
from pages.header import Header
from selftests.test_masking import JWT

ROOT = Path(__file__).resolve().parent.parent
BUILDS = {"3.0.0": "stable", "3.1.0-rc": "release-candidate"}
ISSUE = "https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/7"
CONFTEST = 'pytest_plugins = ["known_defects", "allure_report"]'
REGISTRY = f"""
- issue: ui#7
  title: total is wrong
  url: {ISSUE}
  builds: ["3.0.0"]
  match: total is
  tests:
    - test_booking_sample.py::test_known
    - test_booking_sample.py::test_known_and_dirty
    - test_booking_sample.py::test_different
    - test_booking_sample.py::test_fixed
"""
SAMPLE = f'''
"""Таблица броней: образец. Второе предложение."""

import pytest

from config import USER
from pages.header import Header
from pages.login_page import LoginPage
from pages.registration_page import RegistrationPage

STATE = {{"origins": [{{"localStorage": [{{"name": "key", "value": "opaque-value"}}]}}]}}


class Anything:
    """Вместо страницы и локатора: принимает любой вызов."""

    def __getattr__(self, name):
        return lambda *args, **kwargs: Anything()


class Screen:
    def screenshot(self, timeout):
        return {PNG!r}


class Browser:
    """Настоящий браузер здесь не нужен, хватает этих полей."""
    version = "1.2.3"
    browser_type = type("Type", (), {{"name": "chromium"}})
    contexts = [type("Context", (), {{"pages": [Screen()]}})]


@pytest.fixture(scope="session", autouse=True)
def browser():
    return Browser()


@pytest.mark.br("§8", "BR-04")
def test_steps():
    Header(Anything()).open_section("Номера")
    LoginPage(Anything()).login(USER["email"], USER["password"])


@pytest.mark.parametrize("status", ["pending", "cancelled"])
@pytest.mark.parametrize("change", [lambda: 1], ids=["0_nights"])
def test_params(status, change):
    pass


def test_known():
    assert False, "total is 5"


def test_different():
    assert False, "page is closed"


def test_fixed():
    pass


def test_new_failure():
    assert False, "\\x1b[31mno row\\x1b[0m"


@pytest.fixture
def broken():
    assert False, "no stand"


def test_setup_fails(broken):
    pass


@pytest.fixture
def dirty():
    """Данные для уборки."""
    yield
    assert False, "not deleted"


def test_teardown_fails(dirty):
    pass


def test_known_and_dirty(dirty):
    assert False, "total is 5"


def test_fails_twice(dirty):
    assert False, "own failure"


def test_leaks():
    user = {{"name": "A", "password": "Fresh-pass-1"}}
    print("Bearer", "{JWT}", STATE)
    RegistrationPage(Anything()).fill(user)
    assert user == STATE, f"Fresh-pass-1 {{USER['password']}} {{STATE}}"
'''


@pytest.fixture
def run(pytester, monkeypatch):
    """Функция: запустить тесты SAMPLE на сборке build. Результаты — {имя функции: результат}."""

    def run_pytest(*tests, build="3.0.0", folder="results", options=()):
        pytester.makeconftest(CONFTEST)
        pytester.makepyfile(test_booking_sample=SAMPLE)
        registry = pytester.path / "known_defects.yaml"
        registry.write_text(REGISTRY, encoding="utf-8")
        monkeypatch.setattr(known_defects, "REGISTRY_FILE", registry)
        monkeypatch.setattr(known_defects, "fetch_build_version", lambda: build)
        monkeypatch.setattr(allure_report, "fetch_build", lambda: (build, BUILDS[build]))
        no_warning = ["-W", "ignore::pytest.PytestAssertRewriteWarning"]
        allure = [f"--alluredir={folder}"] if folder else []
        run_pytest.outcome = pytester.runpytest(
            "-p", "no:playwright", *no_warning, *allure, *options,
            *(f"test_booking_sample.py::{test}" for test in tests or [""] if test),
        )  # fmt: skip
        run_pytest.folder = pytester.path / (folder or "results")
        return {result["fullName"].partition("#")[2]: result for result in read(run_pytest.folder)}

    return run_pytest


def read(folder):
    return [json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("*-result.json")]


def labels(result, name):
    return [label["value"] for label in result["labels"] if label["name"] == name]


def attached(result):
    return [item["name"] for item in result.get("attachments", [])]


def content(folder):
    return b"".join(path.read_bytes() for path in folder.iterdir()).decode("utf-8", "replace")


# --- Структура и названия ---


def test_labels_and_steps(run):
    result = run("test_steps")["test_steps"]

    assert result["name"] == "Steps"
    assert labels(result, "feature") == [
        "BR-04. Брони не пересекаются",
        "§8. Вход и регистрация",
    ]
    assert labels(result, "parentSuite") == ["Сборка 3.0.0 (stable)"]
    assert labels(result, "suite") == labels(result, "story") == ["Бронирования"]
    assert labels(result, "subSuite") == ["Таблица броней: образец"]
    assert [step["name"] for step in result["steps"]] == [
        "Открыть раздел «Номера»",
        f"Войти как {USER['email']}",
    ]
    assert result["steps"][1]["parameters"] == [{"name": "password", "value": "***"}]


def test_params_are_readable(run):
    result = run("test_params[0_nights-pending]")["test_params"]

    assert result["name"] == "Params: 0 nights, pending"
    assert result["parameters"] == [{"name": "сборка", "value": "3.0.0"}]
    assert "**Параметр теста:** change = 0 nights" in result["description"]


def test_every_test_file_has_section_and_topic():
    files = list((ROOT / "tests").glob("test_*.py"))
    assert files
    for path in files:
        assert any(path.stem.startswith(start) for start in SECTIONS), path.name
        assert first_sentence(path.read_text(encoding="utf-8").strip('"')), path.name


def test_every_rule_has_title():
    text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py"))
    used = set(re.findall(r'"(BR-\d+|§\d+)"', text))
    assert used and used <= RULES.keys()


def test_step_titles_name_real_arguments():
    restore = add_steps()  # заодно видно, что методы без отчёта не меняются
    try:
        assert hasattr(Header.logout, "__wrapped__")
    finally:
        restore()
    assert not hasattr(Header.logout, "__wrapped__")


# --- Две сборки ---


def test_builds_are_not_glued_and_history_is_stable(run):
    first = run("test_steps", "test_params", folder="first")
    run("test_steps", "test_params")
    run("test_steps", "test_params", build="3.1.0-rc")

    both = read(run.folder)
    ids = {result["historyId"] for result in both}
    assert len(both) == len(ids) == 6
    # По этой паре Allure решает, что результат — повтор.
    keys = {(result["testCaseId"], str(result["parameters"])) for result in both}
    assert len(keys) == 6
    assert {result["historyId"] for result in first.values()} < ids
    text = (run.folder / "environment.properties").read_text("ascii")
    environment = text.replace("\\ ", " ").encode().decode("unicode_escape").splitlines()
    assert "Браузер=Chromium 1.2.3" in environment
    assert "Сборка 3.0.0=stable" in environment
    assert "Сборка 3.1.0-rc=release-candidate" in environment


# --- Исходы ---


def test_known_defect(run):
    result = run("test_known")["test_known"]

    run.outcome.assert_outcomes(xfailed=1)
    assert result["status"] == "skipped"
    assert result["name"] == "[дефект ui#7] Known"
    assert result["statusDetails"]["message"] == "Известный дефект ui#7: total is wrong"
    assert "total is 5" in result["statusDetails"]["trace"]
    assert [(link["type"], link["url"], link["name"]) for link in result["links"]] == [
        ("issue", ISSUE, "ui#7: total is wrong")
    ]
    assert attached(result) == ["Экран в момент ошибки"]


@pytest.mark.parametrize(
    ("test", "text"),
    [("test_different", "the failure is different"), ("test_fixed", "looks fixed on 3.0.0")],
)
def test_other_decisions_of_registry_are_failures(run, test, text):
    result = run(test)[test]

    run.outcome.assert_outcomes(failed=1)
    assert result["status"] == "failed"
    assert text in result["statusDetails"]["message"]
    assert [link["url"] for link in result["links"]] == [ISSUE]


def test_every_failure_has_one_category(run):
    results = run()
    run.outcome.assert_outcomes(passed=4, failed=5, xfailed=2, errors=4)
    categories = json.loads((run.folder / "categories.json").read_text(encoding="utf-8"))
    found = {
        name: [
            category["name"]
            for category in categories
            if result["status"] in category["matchedStatuses"]
            and re.fullmatch(category["messageRegex"], result["statusDetails"]["message"])
        ]
        for name, result in results.items()
        if result["status"] != "passed"
    }
    phase = ["Сбой подготовки или уборки"]
    assert found == {
        "test_known": ["Известные дефекты"],
        "test_different": ["Новые падения"],
        "test_fixed": ["Новые падения"],
        "test_new_failure": ["Новые падения"],
        "test_leaks": ["Новые падения"],
        "test_fails_twice": ["Новые падения"],
        "test_setup_fails": phase,
        "test_teardown_fails": phase,
        "test_known_and_dirty": phase,
    }
    assert results["test_new_failure"]["statusDetails"]["message"].startswith(
        "AssertionError: no row"
    )
    assert attached(results["test_new_failure"]) == ["Экран в момент ошибки"]
    assert "Ошибка уборки" in attached(results["test_fails_twice"])
    assert "Известный дефект ui#7" in results["test_known_and_dirty"]["statusDetails"]["message"]


# --- Секреты и сбои самого отчёта ---


@pytest.mark.parametrize("full", [False, True], ids=["short_output", "full_output"])
def test_secrets_are_masked_on_disk(run, monkeypatch, full):
    if full:
        monkeypatch.setenv("CI", "true")  # с ней pytest печатает весь diff, без неё — сокращает
    result = run("test_leaks", options=["--showlocals"])["test_leaks"]

    run.outcome.assert_outcomes(failed=1)
    assert ("Full diff" in run.outcome.stdout.str()) == full
    assert "stdout" in attached(result)
    text = content(run.folder)
    for secret in ("Fresh-pass-1", "Anna123!", "eyJ", "opaque-value"):
        assert secret not in text
        assert secret in run.outcome.stdout.str()  # консоль не меняется
    assert scan([str(run.folder)]) == 0


def test_broken_masking_writes_nothing_and_does_not_fail_tests(run, monkeypatch):
    def broken(text):
        raise ValueError(text)

    monkeypatch.setattr(allure_report, "mask", broken)
    assert run("test_steps") == {}

    assert run.outcome.ret == pytest.ExitCode.OK
    assert run.outcome.parseoutcomes()["passed"] == 1
    assert "allure report: ValueError" in run.outcome.stdout.str()
    assert list(run.folder.iterdir()) == []


def test_without_alluredir_nothing_is_written(run, pytester):
    run("test_steps", folder=None)

    run.outcome.assert_outcomes(passed=1)
    assert not list(pytester.path.rglob("*-result.json"))
    assert not list(pytester.path.rglob("environment.properties"))


@pytest.mark.parametrize(
    ("code", "expected", "kept"), [(0, 1, True), (1, 2, False), (0, 2, False), (2, 2, True)]
)
def test_incomplete_results_are_dropped(tmp_path, code, expected, kept):
    """Код 2 и так не попадёт на сайт, а в отчёте по нему видно, что успело пройти."""
    folder = tmp_path / "allure-results"
    folder.mkdir()
    (folder / "1-result.json").write_text("{}", encoding="utf-8")

    drop_incomplete_allure(folder, code, expected)

    assert folder.exists() == kept
