"""Плагин pytest: отчёт Allure поверх allure-pytest. Работает только с --alluredir.

- структура: сборка → раздел приложения → тема файла; требования — из маркеров br(...);
- действия страниц становятся шагами, названия даёт @step (pages/step.py);
- один тест на двух сборках — два разных результата, а не повтор;
- известный дефект назван известным и ведёт на issue, у падения есть скриншот;
- всё, что пишется на диск, проходит маскировку секретов (tests/masking.py).

Сбой самого отчёта — только предупреждение: исход тестов от него не зависит.

Результат теста заполняет allure-pytest, а мы его дополняем. Поэтому наши обёртки хуков —
tryfirst, то есть внешние: их код после yield выполняется последним.
"""

import functools
import importlib
import inspect
import json
import pkgutil
import re
import warnings
from contextlib import contextmanager
from importlib.metadata import version as package_version
from pathlib import Path

import allure
import allure_pytest.plugin
import attr
import pytest
import requests
from allure_commons import hookimpl as allure_hookimpl
from allure_commons.logger import AllureFileLogger
from allure_commons.model2 import Label, Link, Parameter, Status, StatusDetails
from allure_commons.types import AttachmentType, LabelType, LinkType
from allure_commons.utils import md5, uuid4

import pages
from config import BASE_URL
from data.requirements import rule_title
from masking import MASK, is_secret_name, mask, remember

# Начало имени файла с тестами → раздел приложения.
SECTIONS = {
    "test_booking_": "Бронирования",
    "test_rooms": "Номера",
    "test_statistics": "Статистика",
    "test_reports": "Отчёты",
    "test_failed_": "Сбои сервера и сети",
    "test_login": "Вход и пользователи",
    "test_registration": "Вход и пользователи",
    "test_session": "Вход и пользователи",
    "test_guest": "Вход и пользователи",
    "test_expired_login": "Вход и пользователи",
    "test_user_switch": "Вход и пользователи",
    "test_smoke": "Вход и пользователи",
}
NO_RULE = "Без номера требования"
ABBREVIATIONS = {"html": "HTML", "csv": "CSV"}
ANSI_COLORS = re.compile(r"\x1b\[[0-9;]*m")
SUITES = {LabelType.PARENT_SUITE, LabelType.SUITE, LabelType.SUB_SUITE}

# Категории: Allure сверяет messageRegex с сообщением целиком.
KNOWN = "Известный дефект"
REGISTRY_SECTION = "Known defects"  # так реестр подписывает своё пояснение к падению
PHASES = {"setup": "Подготовка", "teardown": "Уборка"}
_PHASE = rf"(?:{'|'.join(PHASES.values())}): "
CATEGORIES = [
    {
        "name": "Новые падения",
        "matchedStatuses": [Status.FAILED, Status.BROKEN],
        "messageRegex": rf"(?s)(?!{_PHASE}).*",
    },
    {
        "name": "Известные дефекты",
        "matchedStatuses": [Status.SKIPPED],
        "messageRegex": rf"(?s){KNOWN} .*",
    },
    {
        "name": "Сбой подготовки или уборки",
        "matchedStatuses": [Status.FAILED, Status.BROKEN],
        "messageRegex": rf"(?s){_PHASE}.*",
    },
]


class AllureReportWarning(pytest.PytestWarning):
    """Отчёт Allure неполный. На исход тестов это не влияет."""


@contextmanager
def only_warning():
    """Ошибка отчёта внутри блока становится предупреждением."""
    try:
        yield
    except Exception as error:
        # Без текста ошибки: в нём может быть секрет.
        warnings.warn(AllureReportWarning(f"allure report: {type(error).__name__}"), stacklevel=3)


# --- Запись на диск ---


def clean(value):
    """Убрать секреты и цвета терминала из всех строк объекта Allure, на любой глубине."""
    if isinstance(value, str):
        return mask(ANSI_COLORS.sub("", value))
    if isinstance(value, list):
        value[:] = [clean(item) for item in value]
    elif attr.has(type(value)):
        if isinstance(value, Parameter) and value.value and is_secret_name(value.name):
            value.value = MASK
        for field in attr.fields(type(value)):
            setattr(value, field.name, clean(getattr(value, field.name)))
    return value


class MaskingFileLogger(AllureFileLogger):
    """Единственный путь на диск: без маскировки не пишется ничего."""

    @allure_hookimpl
    def report_result(self, result):
        with only_warning():
            super().report_result(clean(result))

    @allure_hookimpl
    def report_container(self, container):
        """Подготовка и уборка: только фикстуры с шагами или с ошибкой, остальные — шум."""
        with only_warning():
            for name in ("befores", "afters"):
                fixtures = getattr(container, name)
                fixtures[:] = [f for f in fixtures if f.steps or f.status != Status.PASSED]
            if container.befores or container.afters:
                super().report_container(clean(container))

    @allure_hookimpl
    def report_globals(self, globals_item):
        with only_warning():
            super().report_globals(clean(globals_item))

    @allure_hookimpl
    def report_attached_data(self, body, file_name):
        with only_warning():
            if not file_name.endswith(".png"):
                text = body if isinstance(body, str) else bytes(body).decode("utf-8", "replace")
                body = clean(text)
            super().report_attached_data(body, file_name)

    @allure_hookimpl
    def report_attached_file(self, source, file_name):
        """Файлы не прикладываем: в trace и в файлах приложения бывают секреты."""
        warnings.warn(AllureReportWarning(f"file is not attached: {file_name}"), stacklevel=1)


# --- Шаги ---


def flat_arguments(arguments):
    """Аргументы метода для отчёта: словарь с данными формы раскрыт по полям."""
    shown = {}
    for name, value in arguments.items():
        if isinstance(value, dict):
            shown.update(value)
        elif value is not None:
            shown[name] = value
    return shown


def as_step(method):
    """Метод страницы, который пишет себя в отчёт как шаг."""
    signature = inspect.signature(method)

    @functools.wraps(method)
    def call(*args, **kwargs):
        __tracebackhide__ = True
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        arguments = dict(list(bound.arguments.items())[1:])  # без self
        shown = flat_arguments(arguments)
        for name, value in shown.items():
            if is_secret_name(name):
                remember(value)
        context = allure.step(method.step_title.format(**arguments))
        context.params = {
            name: MASK if is_secret_name(name) else str(value)
            for name, value in shown.items()
            if f"{{{name}}}" not in method.step_title
        }
        with context:
            return method(*args, **kwargs)

    return call


def add_steps():
    """Обернуть методы с @step во всех классах pages/. Возвращает функцию, которая всё вернёт."""
    changed = []
    for info in pkgutil.iter_modules(pages.__path__, "pages."):
        module = importlib.import_module(info.name)
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if cls.__module__ != info.name:
                continue
            for name, method in list(vars(cls).items()):
                if hasattr(method, "step_title"):
                    changed.append((cls, name, method))
                    setattr(cls, name, as_step(method))

    def restore():
        for cls, name, method in changed:
            setattr(cls, name, method)

    return restore


# --- Названия и структура ---


def rules_of(item):
    """Правила из маркеров br(...), без повторов."""
    return sorted({rule for mark in item.iter_markers("br") for rule in mark.args})


def section_of(path):
    """Раздел приложения по имени файла с тестами."""
    return next((s for start, s in SECTIONS.items() if path.stem.startswith(start)), path.stem)


def first_sentence(doc):
    """Первое предложение docstring."""
    return re.split(r"\.(?:\s|$)", (doc or "").strip().partition("\n")[0])[0]


def variant(item):
    """Параметры теста: [(имена аргументов, значение)].

    Если id параметра написан в тесте, показываем его: «0 nights» понятнее словаря с данными.
    Иначе — сами значения. Имя браузера пропускаем, оно есть в Environment.
    """
    callspec = getattr(item, "callspec", None)
    if callspec is None:
        return []
    result, rest = [], callspec.id
    browser = callspec.params.get("browser_name")
    if browser:
        rest = rest.removeprefix(browser).removeprefix("-")
    marks = list(item.iter_markers("parametrize"))
    parts = [part for part in getattr(callspec, "_idlist", ()) if part != browser]
    if len(marks) != len(parts):
        return [("вариант", readable(rest))] if rest else []
    for mark, part in zip(marks, parts, strict=True):
        names = mark.args[0] if mark.args else mark.kwargs["argnames"]
        names = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)
        values = [str(callspec.params.get(name)) for name in names]
        automatic = "-".join(v.encode("unicode_escape").decode("ascii") for v in values)
        shown = ", ".join(values) if part == automatic else readable(part)
        result.append((", ".join(names), shown))
    return result


def readable(name):
    return name.replace("_", " ")


def title_of(item, params):
    """test_invalid_booking_is_rejected[0_nights] → «Invalid booking is rejected: 0 nights»."""
    words = getattr(item, "originalname", item.name).removeprefix("test_").split("_")
    text = " ".join(ABBREVIATIONS.get(word, word) for word in words)
    values = ", ".join(value for _, value in params)
    return text[:1].upper() + text[1:] + (f": {values}" if values else "")


# --- Environment ---


def fetch_build():
    """Версия и название сборки. Стенд не ответил — тесты об этом скажут сами."""
    try:
        info = requests.get(f"{BASE_URL}/api/info", timeout=10).json()
        return info["version"], info["build"]
    except (requests.RequestException, KeyError, TypeError, ValueError):
        return "неизвестна", "стенд не ответил"


def write_environment(path, values):
    """Дописать значения: прогоны двух сборок могут лежать в одной папке."""
    old = path.read_text(encoding="ascii").splitlines() if path.is_file() else []
    lines = dict(line.split("=", 1) for line in old if "=" in line)
    for name, value in values.items():
        # Allure читает файл как Java properties: пробел в имени и не-ASCII экранируются.
        name, value = (
            mask(text).encode("unicode_escape").decode("ascii") for text in (name, value)
        )
        lines[name.replace(" ", "\\ ")] = value
    text = "".join(f"{name}={value}\n" for name, value in sorted(lines.items()))
    path.write_text(text, encoding="ascii", newline="\n")


# --- Плагин ---


class AllureReportPlugin:
    def __init__(self, config):
        self.config = config
        self.directory = Path(config.option.allure_report_dir).absolute()
        self.is_worker = hasattr(config, "workerinput")
        self.environment = {}
        self.build = None  # версия и название
        self.browser = None

    @property
    def reporter(self):
        """AllureReporter из allure-pytest, в нём открытый результат теста."""
        return self.config.pluginmanager.get_plugin("allure_listener").allure_logger

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        if session.config.option.collectonly or not session.items:
            return
        self.build = fetch_build()
        version, name = self.build
        self.environment |= {
            f"Сборка {version}": name,
            "Playwright": package_version("playwright"),
        }

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef):
        with only_warning():
            title = first_sentence(fixturedef.func.__doc__)
            if title:
                fixturedef.func.__allure_display_name__ = title
        outcome = yield
        if fixturedef.argname == "browser" and outcome.excinfo is None:
            with only_warning():
                self.browser = outcome.get_result()
                name = self.browser.browser_type.name.capitalize()
                self.environment["Браузер"] = f"{name} {self.browser.version}"

    # --- Файлы на весь прогон: с -n их пишет главный процесс ---

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node):
        self.environment |= getattr(node, "workeroutput", {}).get("allure_environment", {})

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionfinish(self):
        if self.is_worker:
            self.config.workeroutput["allure_environment"] = self.environment
        elif self.environment:
            with only_warning():
                write_environment(self.directory / "environment.properties", self.environment)
                text = json.dumps(CATEGORIES, ensure_ascii=False, indent=2) + "\n"
                (self.directory / "categories.json").write_text(text, "utf-8", newline="\n")

    # --- Результат теста ---

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_makereport(self, item, call):
        report = (yield).get_result()
        with only_warning():
            result = self.reporter.get_test(None)
            noted = getattr(report, "known_defects", None)
            if noted:
                self.apply_registry(noted, report, result)
            elif report.failed and report.when in PHASES:
                self.mark_phase_failure(report, call, result)
            if report.failed or noted:
                self.attach_screenshots(result)

    def apply_registry(self, noted, report, result):
        """Решение реестра (tests/known_defects.py): ссылки на issue и понятный текст."""
        registry = self.config.pluginmanager.get_plugin("known-defects-registry")
        defects = [d for d in registry.defects if d.issue in noted["issues"]]
        for defect in defects:
            name = f"{defect.issue}: {defect.title}"
            result.links.append(Link(LinkType.ISSUE, defect.url, name))
        details = result.statusDetails or StatusDetails()
        if noted["result"] == "xfailed":
            # Без текста ошибки, он есть в trace: по одинаковым сообщениям Allure
            # собирает тесты одного дефекта вместе.
            details.message = "\n".join(f"{KNOWN} {d.issue}: {d.title}" for d in defects)
        else:
            result.status = Status.FAILED
            verdict = "\n".join(text for name, text in report.sections if name == REGISTRY_SECTION)
            details.message = "\n\n".join(filter(None, [verdict, details.message]))
            details.message = details.message or str(report.longrepr)
        result.statusDetails = details

    def mark_phase_failure(self, report, call, result):
        """Сбой фикстуры — не проверка приложения, даже если в ней упал assert."""
        error = call.excinfo.exconly() if call.excinfo else report.longreprtext
        text = f"{PHASES[report.when]}: {error}"
        details = result.statusDetails or StatusDetails()
        # allure-pytest уже записал эту же ошибку, а до неё тест прошёл.
        own_failure = result.status in (Status.FAILED, Status.BROKEN) and details.message != error
        if own_failure:  # тест упал и сам: его ошибка главная
            self.attach(result, "Ошибка уборки", f"{text}\n\n{report.longreprtext}")
            return
        if result.status == Status.SKIPPED:  # известный дефект, а потом сбой уборки
            text = f"{text}\n\n{details.message}"
        result.status = Status.BROKEN
        result.statusDetails = StatusDetails(message=text, trace=report.longreprtext)

    def attach(self, result, name, body, kind=AttachmentType.TEXT):
        self.reporter.attach_data(
            uuid4(), body, name=name, attachment_type=kind, parent_uuid=result.uuid
        )

    def attach_screenshots(self, result):
        """Экран в момент ошибки: страницы ещё открыты, уборка идёт позже."""
        contexts = self.browser.contexts if self.browser else []
        for page in [page for context in contexts for page in context.pages]:
            with only_warning():
                image = page.screenshot(timeout=5_000)
                self.attach(result, "Экран в момент ошибки", image, AttachmentType.PNG)

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_teardown(self, item):
        yield
        with only_warning():
            self.describe(item, self.reporter.get_test(None))

    def describe(self, item, result):
        """Название, параметры и место теста в отчёте."""
        version, build_name = self.build
        build = f"{version} ({build_name})"
        params = variant(item)
        rules = [rule_title(rule) for rule in rules_of(item)] or [NO_RULE]
        issues = [link for link in result.links if link.type == LinkType.ISSUE]
        known = result.status == Status.SKIPPED and issues

        result.name = title_of(item, params)
        if known:
            numbers = ", ".join(link.name.partition(":")[0] for link in issues)
            # В начале: длинные названия Allure обрезает.
            result.name = f"[дефект {numbers}] {result.name}"
        # Allure считает повтором одинаковые testCaseId с одинаковыми параметрами. Поэтому свой id
        # у каждого варианта теста, а сборка — параметр. По historyId он ищет прошлые прогоны.
        result.testCaseId = md5(item.nodeid)
        result.historyId = md5(f"{item.nodeid}\n{version}")
        # Параметр один — сборка: он виден в списках рядом с названием, где остальные уже есть.
        result.parameters = [Parameter(name="сборка", value=version)]

        section = section_of(item.path)
        result.labels = [label for label in result.labels if label.name not in SUITES]
        for name, value in (
            (LabelType.PARENT_SUITE, f"Сборка {build}"),
            (LabelType.SUITE, section),
            (LabelType.SUB_SUITE, first_sentence(item.module.__doc__) or item.path.stem),
            (LabelType.STORY, section),
            *((LabelType.FEATURE, rule) for rule in rules),
        ):
            result.labels.append(Label(name, value))

        about = [f"**Сборка:** {build}", f"**Требования:** {'; '.join(rules)}"]
        about += [f"**Параметр теста:** {name} = {value}" for name, value in params]
        about += [f"**{KNOWN}:** [{link.name}]({link.url})" for link in issues]
        if known:
            about.append(
                "Тест ожидает правильное поведение, а приложение ошибается. Дефект уже описан "
                "в issue, поэтому прогон не считается упавшим."
            )
        result.description = "\n\n".join(filter(None, [result.description, *about]))


# tryfirst: allure-pytest создаёт запись файлов в своём pytest_configure. К этому моменту
# на её месте уже должна стоять маскирующая.
@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    if not getattr(config.option, "allure_report_dir", None):
        return
    if config.pluginmanager.has_plugin("allure_listener"):
        raise pytest.UsageError("allure report: masking must be set up before allure-pytest")
    original = allure_pytest.plugin.AllureFileLogger
    allure_pytest.plugin.AllureFileLogger = MaskingFileLogger
    config.add_cleanup(lambda: setattr(allure_pytest.plugin, "AllureFileLogger", original))
    config.add_cleanup(add_steps())
    config.pluginmanager.register(AllureReportPlugin(config), "allure-report")
