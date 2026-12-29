"""Проверка реестра известных дефектов: по тесту на каждое поведение.

Каждый тест запускает отдельный pytest (pytester) на временных тестах и реестре.
Версия сборки поддельная: стенд и браузер не нужны.
"""

import pytest
import requests

import known_defects

BUILD = "3.0.0"
real_fetch_build_version = known_defects.fetch_build_version

UI_URL = "https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/7"
API_URL = "https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/7"

REGISTRY = """
- issue: ui#7
  title: total is wrong
  url: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/7
  builds: ["3.0.0"]
  match: ["never seen", "total is \\\\d+"]
  tests:
    - tests/test_sample.py::test_defect
    - tests/test_sample.py::test_colored
    - tests/test_sample.py::test_other_failure
    - tests/test_sample.py::test_fixed
    - tests/test_sample.py::test_broken_setup
    - tests/test_sample.py::test_broken_teardown
    - tests/test_sample.py::test_every_case
    - tests/test_sample.py::test_one_case[bad]
    - tests/test_sample.py::test_in_browser[bad]
"""

SAMPLE = """
import pytest


@pytest.fixture
def broken_setup():
    raise RuntimeError("total is 5")


@pytest.fixture
def broken_teardown():
    yield
    raise RuntimeError("total is 5")


def test_defect():
    raise AssertionError("total is 5")


def test_colored():
    raise AssertionError("total is \\x1b[31m5\\x1b[0m")


def test_other_failure():
    raise AssertionError("page is closed")


def test_fixed():
    pass


def test_broken_setup(broken_setup):
    pass


def test_broken_teardown(broken_teardown):
    raise AssertionError("total is 5")


@pytest.mark.parametrize("case", ["a", "b"])
def test_every_case(case):
    raise AssertionError("total is 5")


@pytest.mark.parametrize("case", ["bad", "good"])
def test_one_case(case):
    assert case == "good", "total is 5"


# Как в pytest-playwright: имя браузера — первый параметр, test_in_browser[chromium-bad].
@pytest.mark.parametrize("case", ["bad", "good"])
@pytest.mark.parametrize("browser_name", ["chromium", "firefox"])
def test_in_browser(browser_name, case):
    assert case == "good", "total is 5"


def test_not_in_registry():
    pass
"""


@pytest.fixture
def requested_versions(monkeypatch):
    """Подменить запрос версии и считать, сколько раз он выполнен."""
    requested = []

    def fetch():
        requested.append(BUILD)
        return BUILD

    monkeypatch.setattr(known_defects, "fetch_build_version", fetch)
    return requested


@pytest.fixture
def run(pytester, monkeypatch, requested_versions):
    """Функция: запустить тесты SAMPLE по именам; без имён — полный прогон."""

    def run_pytest(*tests, registry=REGISTRY, options=()):
        pytester.makeini("[pytest]\ntestpaths = tests\nmarkers = serial")
        tests_dir = pytester.path / "tests"
        tests_dir.mkdir(exist_ok=True)
        (tests_dir / "test_sample.py").write_text(SAMPLE, encoding="utf-8")
        registry_file = pytester.path / "known_defects.yaml"
        registry_file.write_text(registry, encoding="utf-8")
        monkeypatch.setattr(known_defects, "REGISTRY_FILE", registry_file)
        node_ids = [f"tests/test_sample.py::{test}" for test in tests]
        # Плагин уже импортирован этим файлом, поэтому pytest предупреждал бы в каждом запуске.
        no_warning = ["-W", "ignore::pytest.PytestAssertRewriteWarning"]
        # Плагин Playwright не работает во вложенном запуске.
        plugins = ["-p", "no:playwright", "-p", "known_defects"]
        return pytester.runpytest(*plugins, "-rx", *no_warning, *options, *node_ids)

    return run_pytest


@pytest.mark.parametrize("test", ["test_defect", "test_colored"])
def test_known_failure_is_xfailed(run, test):
    result = run(test)

    result.assert_outcomes(xfailed=1)
    assert result.ret == pytest.ExitCode.OK
    result.stdout.fnmatch_lines([f"XFAIL *{test} - known defect ui#7: total is wrong ({UI_URL})"])


def test_other_failure_stays_failed(run):
    result = run("test_other_failure")

    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*page is closed*",
            "expected known defect ui#7, but the failure is different — investigate",
            "  expected match: never seen",
            "  expected match: total is \\d+",
        ]
    )


def test_passed_test_looks_fixed(run):
    result = run("test_fixed")

    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["ui#7 looks fixed on 3.0.0: test passed — close the issue and remove the entry *"]
    )


def test_setup_error_is_not_hidden(run):
    run("test_broken_setup").assert_outcomes(errors=1)


def test_teardown_error_is_not_hidden(run):
    result = run("test_broken_teardown")

    result.assert_outcomes(xfailed=1, errors=1)
    assert result.ret == pytest.ExitCode.TESTS_FAILED


def test_entry_does_not_work_on_other_build(run):
    registry = REGISTRY.replace('builds: ["3.0.0"]', 'builds: ["2.9.0"]')

    result = run("test_defect", "test_fixed", registry=registry)

    result.assert_outcomes(failed=1, passed=1)
    result.stdout.fnmatch_lines(["no entries for this build, registry not applied"])


# --- Node id ---


def test_id_without_params_covers_every_case(run):
    run("test_every_case").assert_outcomes(xfailed=2)


def test_id_with_params_covers_one_case(run):
    run("test_one_case").assert_outcomes(xfailed=1, passed=1)


def test_id_without_browser_works_in_every_browser(run):
    result = run("test_in_browser")

    result.assert_outcomes(xfailed=2, passed=2)


def test_id_with_browser_works_only_in_it(run):
    registry = REGISTRY.replace("test_in_browser[bad]", "test_in_browser[chromium-bad]")

    result = run("test_in_browser", registry=registry)

    result.assert_outcomes(xfailed=1, failed=1, passed=2)


STALE = REGISTRY + "    - tests/test_sample.py::test_one_case[removed]\n"
STALE_WARNING = "*test_one_case[[]removed[]] (ui#7) is not among collected tests*"


def test_unknown_id_is_reported_in_full_run(run):
    result = run(registry=STALE)

    result.stdout.fnmatch_lines([STALE_WARNING])
    # О тестах, которые есть, предупреждений нет.
    assert result.stdout.str().count("is not among collected tests") == 1


@pytest.mark.parametrize(
    "tests,options",
    [(["test_one_case"], []), ([], ["-k", "one_case"]), ([], ["--lf"])],
    ids=["one_test", "k", "lf"],
)
def test_unknown_id_is_not_reported_in_partial_run(run, tests, options):
    result = run(*tests, registry=STALE, options=options)

    result.stdout.no_fnmatch_line(STALE_WARNING)


# --- Ошибки в реестре ---


@pytest.mark.parametrize(
    "registry,message",
    [
        (REGISTRY.replace("  title: total is wrong\n", ""), "entry 1: missing fields ['title']"),
        (REGISTRY + "  build: 1\n", "entry 1 (ui#7): unknown fields ['build']"),
        (REGISTRY.replace("never seen", "("), "entry 1 (ui#7): bad match regex '('"),
        (REGISTRY.replace('["3.0.0"]', "3.0.0"), "(ui#7): builds must be a non-empty list"),
        ("issue: 7", "expected a list of defects"),
        ("- issue: [", "not a valid YAML file"),
    ],
    ids=["missing_field", "unknown_field", "bad_regex", "builds_not_list", "not_list", "not_yaml"],
)
def test_broken_registry_stops_run(run, registry, message):
    result = run("test_fixed", registry=registry)

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert message in result.stderr.str()


@pytest.mark.parametrize("issue", ["7", "'7'", "'#7'", "web#7", "ui#", "ui#07", "ui-7", "ui#7a"])
def test_issue_without_project_stops_run(run, issue):
    result = run("test_defect", registry=REGISTRY.replace("issue: ui#7", f"issue: {issue}"))

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    message = "entry 1: issue must be a project and a number, like ui#6 or api#6, got "
    assert message in result.stderr.str()


@pytest.mark.parametrize(
    "url",
    [API_URL, UI_URL.removesuffix("7") + "8", f"{UI_URL}1", "https://example.com/issues/7"],
    ids=["other_project", "other_number", "longer_number", "other_site"],
)
def test_url_of_other_issue_stops_run(run, url):
    result = run("test_defect", registry=REGISTRY.replace(UI_URL, url))

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert f"entry 1 (ui#7): url must be {UI_URL}, got {url}" in result.stderr.str()


# --- Одинаковые номера в двух проектах ---

# Свой тест у каждого проекта и один общий: он есть в обеих записях.
SAME_NUMBER = f"""
- issue: ui#7
  title: total is wrong
  url: {UI_URL}
  builds: ["3.0.0"]
  match: total is 5
  tests:
    - tests/test_sample.py::test_defect
    - tests/test_sample.py::test_other_failure
- issue: api#7
  title: page is closed too early
  url: {API_URL}
  builds: ["3.0.0"]
  match: page is closed
  tests:
    - tests/test_sample.py::test_other_failure
    - tests/test_sample.py::test_fixed
"""


@pytest.mark.parametrize("options", [[], ["-n", "2"]], ids=["one_process", "parallel"])
def test_same_number_in_two_projects_is_counted_apart(pytester, run, options):
    pytester.makeconftest(PARALLEL_CONFTEST)

    result = run(
        "test_defect", "test_other_failure", "test_fixed", registry=SAME_NUMBER, options=options
    )

    # Общий тест упал так, как описано в api#7, поэтому для ui#7 он не считается.
    result.assert_outcomes(xfailed=2, failed=1)
    result.stdout.fnmatch_lines(
        [
            "issue    xfailed  different  fixed  title",
            "ui#7           1          0      0  total is wrong",
            "api#7          1          0      1  page is closed too early",
            "  tests/test_sample.py::test_fixed: api#7 looks fixed*",
        ]
    )
    result.stdout.fnmatch_lines_random(
        [
            f"XFAIL *test_defect - known defect ui#7: total is wrong ({UI_URL})",
            f"XFAIL *test_other_failure - known defect api#7: page is closed too early ({API_URL})",
        ]
    )


# --- Сводка, отключение, версия сборки ---


def test_summary_counts_results(run):
    result = run("test_defect", "test_every_case", "test_other_failure", "test_fixed")

    result.stdout.fnmatch_lines(
        [
            "*known defects on 3.0.0*",
            "issue    xfailed  different  fixed  title",
            "ui#7           3          1      1  total is wrong",
            "  tests/test_sample.py::test_other_failure: *the failure is different*",
            "  tests/test_sample.py::test_fixed: ui#7 looks fixed*",
        ]
    )


def test_registry_can_be_turned_off(run, requested_versions):
    result = run("test_defect", "test_fixed", options=["--no-known-defects"])

    result.assert_outcomes(failed=1, passed=1)
    result.stdout.fnmatch_lines(["known defects: off *"])
    assert requested_versions == []


def test_build_is_requested_once(run, requested_versions):
    run()

    assert len(requested_versions) == 1


@pytest.mark.parametrize(
    "tests,options",
    [(["test_not_in_registry"], []), ([], ["--collect-only"])],
    ids=["no_registry_tests", "collect_only"],
)
def test_build_is_not_requested_without_need(run, requested_versions, tests, options):
    result = run(*tests, options=options)

    assert result.ret == pytest.ExitCode.OK
    assert requested_versions == []


def test_unavailable_app_stops_run(run, monkeypatch):
    def refuse(url, timeout):
        raise requests.ConnectionError

    monkeypatch.setattr(known_defects, "fetch_build_version", real_fetch_build_version)
    monkeypatch.setattr(requests, "get", refuse)

    result = run("test_defect")

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    output = result.stdout.str() + result.stderr.str()
    assert "cannot get the build version" in output
    assert "ConnectionError" in output


# --- Параллельный запуск (pytest-xdist) ---

# В процессах xdist monkeypatch не действует: те же подмены делает conftest.py.
PARALLEL_CONFTEST = """
from pathlib import Path

import known_defects

known_defects.REGISTRY_FILE = Path(__file__).with_name("known_defects.yaml")
known_defects.fetch_build_version = lambda: "3.0.0"
"""
# Второй файл: с --dist loadfile его тесты идут в другом процессе.
SECOND_FILE = """
import pytest


def test_defect():
    raise AssertionError("total is 6")


def test_fixed():
    pass


@pytest.mark.serial
def test_serial_defect():
    raise AssertionError("total is 7")
"""
SECOND_FILE_TESTS = """\
    - tests/test_second.py::test_defect
    - tests/test_second.py::test_fixed
    - tests/test_second.py::test_serial_defect
"""
PARALLEL = ["-p", "parallel_run", "-n", "2", "--dist", "loadfile"]


@pytest.fixture
def run_two_files(pytester, run):
    """Функция: запустить тесты из двух файлов, по умолчанию в двух процессах."""

    def run_pytest(*tests, registry=REGISTRY, conftest=PARALLEL_CONFTEST, options=PARALLEL):
        pytester.makeconftest(conftest)
        pytester.makepyfile(**{"tests/test_second": SECOND_FILE})
        return run(*tests, registry=registry + SECOND_FILE_TESTS, options=options)

    return run_pytest


def test_parallel_run_has_one_summary_with_total_counts(run_two_files):
    result = run_two_files()

    # Правила исходов те же, что и без -n: xfailed 8+1, failed 2+1 и т. д.
    result.assert_outcomes(xfailed=9, failed=3, passed=4, errors=2)
    result.stdout.fnmatch_lines(
        [
            "*known defects on 3.0.0*",
            "issue    xfailed  different  fixed  title",
            "ui#7           9          1      2  total is wrong",
        ]
    )
    output = result.stdout.str()
    assert output.count("known defects on 3.0.0") == 1
    for test in ("test_sample.py::test_fixed", "test_second.py::test_fixed"):
        assert output.count(f"  tests/{test}: ui#7 looks fixed") == 1


def test_unknown_id_is_reported_once_in_parallel_run(run_two_files):
    result = run_two_files(registry=STALE)

    # Тест serial есть в реестре и не запускался, но о нём предупреждения нет.
    result.stdout.fnmatch_lines([STALE_WARNING])
    assert result.stdout.str().count("is not among collected tests") == 1


@pytest.mark.parametrize(
    "options",
    [["-m", "serial"], [*PARALLEL, "-k", "test_defect"]],
    ids=["serial_only", "parallel_k"],
)
def test_unknown_id_is_not_reported_in_part_of_parallel_run(run_two_files, options):
    result = run_two_files(registry=STALE, options=options)

    result.stdout.no_fnmatch_line("*is not among collected tests*")


def test_unavailable_app_stops_parallel_run(run_two_files):
    conftest = PARALLEL_CONFTEST.replace(
        'fetch_build_version = lambda: "3.0.0"', 'BASE_URL = "http://127.0.0.1:1"'
    )

    result = run_two_files(conftest=conftest)

    assert result.ret == pytest.ExitCode.USAGE_ERROR
    assert "cannot get the build version" in result.stdout.str() + result.stderr.str()
