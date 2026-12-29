"""Плагин pytest: известные дефекты из tests/known_defects.yaml.

Если на текущей сборке дефект известен, тест из его записи получает один из трёх исходов:
- упал, и текст исключения совпал с match, → xfailed со ссылкой на issue;
- упал иначе → failed, «failure is different — investigate»;
- прошёл → failed, «looks fixed»: пора закрыть issue и убрать запись.

Ошибки подготовки и уборки реестр не меняет. На других сборках запись не действует.
Выключить реестр: --no-known-defects. Подробнее — docs/development.md.

При параллельном запуске (pytest-xdist) исходы меняет процесс, в котором шёл тест. Результат
он кладёт в отчёт о тесте, а считает и печатает сводку главный процесс: она одна на прогон.
"""

import re
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest
import requests
import yaml

from config import BASE_URL

REGISTRY_FILE = Path(__file__).resolve().parent / "known_defects.yaml"
FIELDS = ("issue", "title", "url", "builds", "match", "tests")
# Номера issue у проектов совпадают: ui#6 и api#6 — разные дефекты. Поэтому номер — с проектом.
PROJECTS = {
    "ui": "https://github.com/warmanofmars-star/qa-bookings-ui-tests",
    "api": "https://github.com/warmanofmars-star/qa-bookings-api-tests",
}
ISSUE = re.compile(rf"({'|'.join(PROJECTS)})#([1-9][0-9]*)")
# Цвета терминала: Playwright и pytest добавляют их в текст ошибки.
ANSI_COLORS = re.compile(r"\x1b\[[0-9;]*m")
# С этими параметрами pytest собирает или запускает не все тесты.
PARTIAL_RUN_OPTIONS = (
    "keyword",
    "markexpr",
    "deselect",
    "ignore",
    "ignore_glob",
    "lf",
    "stepwise",
)


class KnownDefectsWarning(pytest.PytestWarning):
    """В реестре есть node id, которого нет среди тестов."""


@dataclass(frozen=True)
class Defect:
    """Одна запись реестра."""

    issue: str  # проект и номер: ui#6, api#6
    title: str
    url: str
    builds: tuple
    match: tuple  # достаточно совпадения с одним из шаблонов
    tests: tuple

    def matches(self, text):
        return any(pattern.search(text) for pattern in self.match)


# --- Чтение реестра ---


def load_registry(path):
    """Прочитать реестр. Любая ошибка в нём останавливает запуск."""
    try:
        entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    except yaml.YAMLError as error:
        raise pytest.UsageError(f"{path.name}: not a valid YAML file: {error}") from None
    if not isinstance(entries, list):
        raise pytest.UsageError(f"{path.name}: expected a list of defects")
    return [read_entry(entry, f"{path.name}, entry {n}") for n, entry in enumerate(entries, 1)]


def read_entry(entry, where):
    if not isinstance(entry, dict):
        raise pytest.UsageError(f"{where}: expected fields {list(FIELDS)}")
    missing = [field for field in FIELDS if field not in entry]
    if missing:
        raise pytest.UsageError(f"{where}: missing fields {missing}")
    issue = entry["issue"]
    url = issue_url(issue, where)
    where = f"{where} ({issue})"
    unknown = [field for field in entry if field not in FIELDS]
    if unknown:
        raise pytest.UsageError(f"{where}: unknown fields {unknown}")
    if entry["url"] != url:
        raise pytest.UsageError(f"{where}: url must be {url}, got {entry['url']}")

    match = entry["match"]
    patterns = text_list([match] if isinstance(match, str) else match, "match", where)
    return Defect(
        issue=issue,
        title=entry["title"],
        url=url,
        builds=text_list(entry["builds"], "builds", where),
        match=tuple(compile_pattern(pattern, where) for pattern in patterns),
        tests=text_list(entry["tests"], "tests", where),
    )


def issue_url(issue, where):
    """Адрес issue по номеру с проектом: ui#6 → …/qa-bookings-ui-tests/issues/6."""
    found = ISSUE.fullmatch(issue) if isinstance(issue, str) else None
    if not found:
        raise pytest.UsageError(
            f"{where}: issue must be a project and a number, like ui#6 or api#6, got {issue!r}"
        )
    project, number = found.groups()
    return f"{PROJECTS[project]}/issues/{number}"


def text_list(value, field, where):
    if not isinstance(value, list) or not value:
        raise pytest.UsageError(f"{where}: {field} must be a non-empty list")
    if not all(isinstance(item, str) and item for item in value):
        raise pytest.UsageError(f"{where}: every item of {field} must be a non-empty string")
    return tuple(value)


def compile_pattern(pattern, where):
    try:
        return re.compile(pattern)
    except re.error as error:
        raise pytest.UsageError(f"{where}: bad match regex {pattern!r}: {error}") from None


# --- Сборка и node id ---


def fetch_build_version():
    """Версия из GET /api/info. Стенд не отвечает — остановка с понятной причиной."""
    url = f"{BASE_URL}/api/info"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()["version"]
    except (requests.RequestException, KeyError) as error:
        # Не pytest.exit: главный процесс xdist не показал бы его текст.
        raise pytest.UsageError(
            f"known defects: cannot get the build version from {url} ({type(error).__name__}); "
            "start the app or run with --no-known-defects"
        ) from None


def node_ids(item):
    """Все варианты node id, под которыми тест может стоять в реестре.

    test_x[chromium-user] → ещё test_x[user] и test_x. Имя браузера добавляет
    pytest-playwright, поэтому запись без него действует в любом браузере.
    """
    test, bracket, params = item.nodeid.partition("[")
    if not bracket:
        return {test}
    ids = {item.nodeid, test}
    browser = getattr(item, "callspec", None) and item.callspec.params.get("browser_name")
    if browser and params.startswith(f"{browser}-"):
        ids.add(f"{test}[{params.removeprefix(f'{browser}-')}")
    return ids


def is_full_run(config):
    """Запущены все тесты из testpaths, без отбора."""
    if any(config.getoption(option, None) for option in PARTIAL_RUN_OPTIONS):
        return False
    if any("::" in arg for arg in config.args):
        return False
    testpaths = {(config.rootpath / path).resolve() for path in config.getini("testpaths")}
    return testpaths == {(config.invocation_params.dir / arg).resolve() for arg in config.args}


# --- Плагин ---


class KnownDefectsPlugin:
    def __init__(self, config):
        self.config = config
        self.defects = load_registry(REGISTRY_FILE)
        self.version = None  # запрашивается, только если в запуске есть тесты из реестра
        self.counts = {defect: Counter() for defect in self.defects}
        self.attention = []  # тесты, с которыми нужно что-то сделать
        self.collected = set()  # все node id до отбора тестов

    def defects_of(self, item):
        ids = node_ids(item)
        return [defect for defect in self.defects if ids.intersection(defect.tests)]

    # tryfirst: раньше, чем при -n уберут тесты с маркером serial. Они есть, просто не сейчас.
    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_modifyitems(self, items):
        self.collected = set().union(*(node_ids(item) for item in items))

    def pytest_collection_finish(self, session):
        if session.testsfailed or not is_full_run(self.config):
            return
        # Тесты собирает каждый процесс xdist, а предупреждает только первый.
        if getattr(self.config, "workerinput", {"workerid": "gw0"})["workerid"] != "gw0":
            return
        for defect in self.defects:
            for test in defect.tests:
                if test not in self.collected:
                    warnings.warn(
                        KnownDefectsWarning(
                            f"{REGISTRY_FILE.name}: {test} ({defect.issue}) is not among "
                            "collected tests — renamed or removed? Update the registry."
                        ),
                        stacklevel=1,
                    )

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        if not session.config.option.collectonly and any(map(self.defects_of, session.items)):
            self.version = fetch_build_version()
            if hasattr(self.config, "workeroutput"):
                self.config.workeroutput["known_defects_version"] = self.version

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node):
        """Главный процесс xdist сам тесты не запускает: версию для сводки сообщают остальные."""
        output = getattr(node, "workeroutput", {})
        self.version = output.get("known_defects_version", self.version)

    # trylast: отчёт меняется раньше, чем его прочитают остальные плагины.
    @pytest.hookimpl(wrapper=True, trylast=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        # Подготовка и уборка (setup, teardown) — не проверка продукта.
        if report.when == "call" and not report.skipped:
            defects = [d for d in self.defects_of(item) if self.version in d.builds]
            if defects:
                self.apply(defects, report, call)
        return report

    def apply(self, defects, report, call):
        """Изменить исход теста, для которого есть действующие записи."""
        if report.passed:
            message = "\n".join(
                f"{d.issue} looks fixed on {self.version}: test passed — "
                f"close the issue and remove the entry from {REGISTRY_FILE.name} ({d.url})"
                for d in defects
            )
            report.outcome = "failed"
            report.longrepr = message
            self.note(defects, "fixed", report, message)
            return

        # Только текст исключения: вид трассировки зависит от настроек запуска.
        text = ANSI_COLORS.sub("", str(call.excinfo.value))
        known = [defect for defect in defects if defect.matches(text)]
        if known:
            report.outcome = "skipped"
            report.wasxfail = "; ".join(
                f"known defect {d.issue}: {d.title} ({d.url})" for d in known
            )
            self.note(known, "xfailed", report)
            return

        message = "\n".join(
            f"expected known defect {d.issue}, but the failure is different — investigate\n"
            + "\n".join(f"  expected match: {pattern.pattern}" for pattern in d.match)
            for d in defects
        )
        report.sections.append(("Known defects", message))
        self.note(defects, "different", report, message)

    def note(self, defects, result, report, message=""):
        """Записать результат в отчёт. Только простые типы: xdist пересылает отчёт."""
        report.known_defects = {
            "issues": [defect.issue for defect in defects],
            "result": result,
            "attention": f"{report.nodeid}: {message.splitlines()[0]}" if message else "",
        }

    def pytest_runtest_logreport(self, report):
        """Посчитать результат. Главный процесс xdist получает здесь отчёты всех остальных."""
        noted = getattr(report, "known_defects", None)
        if not noted:
            return
        for defect in self.defects:
            if defect.issue in noted["issues"]:
                self.counts[defect][noted["result"]] += 1
        if noted["attention"]:
            self.attention.append(noted["attention"])

    def pytest_terminal_summary(self, terminalreporter):
        if self.version is None:
            return
        active = [defect for defect in self.defects if self.version in defect.builds]
        terminalreporter.write_sep("=", f"known defects on {self.version}")
        if not active:
            terminalreporter.write_line("no entries for this build, registry not applied")
            return
        terminalreporter.write_line("issue    xfailed  different  fixed  title")
        for defect in active:
            counts = self.counts[defect]
            terminalreporter.write_line(
                f"{defect.issue:<7}  {counts['xfailed']:>7}  {counts['different']:>9}  "
                f"{counts['fixed']:>5}  {defect.title}"
            )
        for line in self.attention:
            terminalreporter.write_line(f"  {line}", red=True)


def pytest_addoption(parser):
    parser.addoption(
        "--no-known-defects",
        action="store_true",
        help="ignore tests/known_defects.yaml: every test reports its real outcome",
    )


def pytest_configure(config):
    if not config.getoption("no_known_defects"):
        config.pluginmanager.register(KnownDefectsPlugin(config), "known-defects-registry")


def pytest_report_header(config):
    if config.getoption("no_known_defects"):
        return f"known defects: off ({REGISTRY_FILE.name} is ignored)"
    return f"known defects: {REGISTRY_FILE.name}"
