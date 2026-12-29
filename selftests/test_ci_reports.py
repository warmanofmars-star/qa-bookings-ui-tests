"""Проверка ci/run_tests.py (общий отчёт и код выхода) и ci/junit_summary.py (сводка).

Docker, стенд и браузер не нужны.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from ci.junit_summary import render
from ci.run_tests import merge, verdict

ROOT = Path(__file__).resolve().parent.parent
PASSED = '<testcase classname="tests.test_a" name="test_ok" time="1.5"/>'
FAILED = (
    '<testcase classname="tests.test_a" name="test_bad[user]" time="2">'
    '<failure message="AssertionError: #x1B[31mНет строки#x1B[0m&#10;Actual value: 1">'
    "trace</failure>"
    "</testcase>"
)
TEARDOWN_ERROR = (
    '<testcase classname="tests.test_a" name="test_bad[user]" time="0">'
    '<error message="failed on teardown">trace</error></testcase>'
)
SKIPPED = (
    '<testcase classname="tests.test_a" name="test_skip">'
    '<skipped type="pytest.skip" message="later"/></testcase>'
)
UI_6 = "known defect ui#6: Table is empty | last page (https://github.com/o/ui/issues/6)"
UI_16 = "known defect ui#16: Window (form) stays open (https://github.com/o/ui/issues/16)"


def xfailed(name, reason):
    return (
        f'<testcase classname="tests.test_a" name="{name}">'
        f'<skipped type="pytest.xfail" message="{reason}"/></testcase>'
    )


SERIAL = '<testcase classname="tests.test_b" name="test_alone" time="1"/>'


@pytest.fixture
def report(tmp_path):
    """Функция: файл отчёта с этими testcase. Возвращает путь."""

    def write(name, *cases):
        path = tmp_path / name
        body = "".join(cases)
        path.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>", encoding="utf-8")
        return path

    return write


def names(root):
    return [case.get("name") for case in root.iter("testcase")]


# --- Общий отчёт и код выхода ---


def test_two_reports_become_one(report):
    root, problems = merge([report("p.xml", PASSED, SKIPPED), report("s.xml", SERIAL)])

    assert sorted(names(root)) == ["test_alone", "test_ok", "test_skip"]
    [suite] = root
    assert (suite.get("tests"), suite.get("skipped"), suite.get("time")) == ("3", "1", "2.500")
    assert verdict([0, 0], root, 3, problems)[0] == 0


def test_failed_test_gives_code_1(report):
    root, problems = merge([report("p.xml", PASSED, FAILED), report("s.xml", SERIAL)])

    assert root[0].get("failures") == "1"
    assert verdict([1, 0], root, 3, problems)[0] == 1


def test_known_defect_is_not_a_failure(report):
    root, problems = merge([report("p.xml", xfailed("test_x", UI_6)), report("s.xml", SERIAL)])

    assert verdict([0, 0], root, 2, problems)[0] == 0


def test_failure_and_teardown_error_are_one_test(report):
    root, problems = merge([report("p.xml", FAILED, TEARDOWN_ERROR), report("s.xml", SERIAL)])

    assert sorted(names(root)) == ["test_alone", "test_bad[user]"]
    assert verdict([1, 0], root, 2, problems)[0] == 1


def test_test_from_both_runs_is_a_problem(report):
    root, problems = merge([report("p.xml", PASSED), report("s.xml", PASSED)])

    assert names(root) == ["test_ok"]
    assert "есть в обоих запусках" in problems[0]
    assert verdict([0, 0], root, 1, problems)[0] == 2


def test_lost_test_is_a_problem(report):
    root, problems = merge([report("p.xml", PASSED), report("s.xml", SERIAL)])

    code, notes = verdict([0, 0], root, 3, problems)

    assert (code, notes) == (2, ["собрано тестов 3, а в отчёте 2"])


@pytest.mark.parametrize("content", [None, "", "<testsuites><testsuite>"])
def test_missing_or_broken_report_is_a_problem(report, tmp_path, content):
    bad = tmp_path / "bad.xml"
    if content is not None:
        bad.write_text(content, encoding="utf-8")

    root, problems = merge([bad, report("s.xml", SERIAL)])

    # Второй отчёт не пропадает, но прогон не считается успешным.
    assert names(root) == ["test_alone"]
    assert len(problems) == 1
    assert verdict([0, 0], root, 1, problems)[0] == 2


def test_reports_without_tests_give_code_2(report):
    root, problems = merge([report("p.xml"), report("s.xml")])

    assert verdict([5, 5], root, 0, problems) == (2, ["в отчёте нет тестов"])


@pytest.mark.parametrize(("codes", "expected"), [([0, 5], 0), ([2, 0], 2), ([1, 0], 2)])
def test_pytest_codes(report, codes, expected):
    root, problems = merge([report("p.xml", PASSED), report("s.xml")])

    assert verdict(codes, root, 1, problems)[0] == expected


# --- Сводка ---


def test_summary_of_usual_report(report):
    text = "\n".join(render(report("r.xml", PASSED, SKIPPED), "3.0.0 (gate)", "0"))

    assert "### UI-тесты: 3.0.0 (gate)" in text
    assert "код 0 — новых падений нет" in text
    assert "| 2 | 1 | 0 | 0 | 1 |" in text
    assert "Упавших тестов нет." in text
    assert "Известные дефекты" not in text


def test_summary_shows_first_line_of_failure(report):
    text = "\n".join(render(report("r.xml", PASSED, FAILED), "rc", "1"))

    assert "| 2 | 1 | 1 | 0 | 0 |" in text
    assert "- `tests.test_a::test_bad[user]` — `AssertionError: Нет строки`" in text
    assert "Actual value" not in text


def test_summary_counts_known_defects(report):
    cases = [
        xfailed("test_x", UI_16),
        xfailed("test_y", f"{UI_6}; {UI_16}"),
    ]

    lines = render(report("r.xml", *cases), "rc", "0")

    assert "| 2 | 0 | 0 | 2 | 0 |" in lines
    assert lines[-2:] == [
        "| [ui#6](https://github.com/o/ui/issues/6) | Table is empty \\| last page | 1 |",
        "| [ui#16](https://github.com/o/ui/issues/16) | Window (form) stays open | 2 |",
    ]


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        pytest.param(None, "**Отчёта нет**", id="no_file"),
        pytest.param("", "**Отчёта нет**", id="empty_file"),
        pytest.param("<testsuites><test", "**Отчёт повреждён**", id="broken"),
        pytest.param("<testsuites/>", "**В отчёте нет тестов**", id="no_tests"),
    ],
)
def test_summary_without_results(tmp_path, content, expected):
    """Настоящий запуск скрипта: код 0 и ни одной таблицы с нулями."""
    path = tmp_path / "r.xml"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    command = [sys.executable, "ci/junit_summary.py", str(path), "--build", "rc", "--exit-code", ""]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8")

    assert result.returncode == 0, result.stderr
    assert expected in result.stdout
    assert "passed" not in result.stdout
