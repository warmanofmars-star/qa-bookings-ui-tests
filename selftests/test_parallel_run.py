"""Проверка плагина tests/parallel_run.py: маркер serial и предел числа процессов."""

import pytest

from data.builders import MAX_PROCESSES

SAMPLE = """
import pytest


def test_usual():
    pass


@pytest.mark.serial
def test_alone():
    pass
"""
HINT = "serial tests not run with -n: 1. Run them now: python -m pytest -m serial"


@pytest.fixture
def run(pytester):
    """Функция: запустить SAMPLE с этими параметрами pytest."""

    def run_pytest(*options):
        pytester.makeini("[pytest]\nmarkers = serial")
        pytester.makepyfile(SAMPLE)
        return pytester.runpytest("-p", "no:playwright", "-p", "parallel_run", "-v", *options)

    return run_pytest


def test_every_test_runs_without_n(run):
    result = run()

    result.assert_outcomes(passed=2)
    result.stdout.no_fnmatch_line("*serial tests not run*")


def test_serial_test_does_not_run_with_n(run):
    result = run("-n", "2")

    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*PASSED*::test_usual*", HINT])
    result.stdout.no_fnmatch_line("*::test_alone*")


def test_serial_tests_run_separately(run):
    result = run("-m", "serial")

    result.assert_outcomes(passed=1, deselected=1)
    result.stdout.fnmatch_lines(["*::test_alone PASSED*"])


def test_too_many_processes_stop_run(run):
    result = run("-n", str(MAX_PROCESSES + 1))

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert f"at most {MAX_PROCESSES} processes" in result.stderr.str()
