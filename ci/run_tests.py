"""Запуск тестов внутри образа: сначала параллельные, затем serial, и один отчёт на оба запуска.

    python ci/run_tests.py [аргументы pytest]

Запускает ci/run.sh. Результат в /reports: junit.xml, screenshots/ упавших тестов
и allure-results/ для отчёта Allure. На код выхода Allure не влияет.
Коды: 0 — все прошли, 1 — есть упавшие, 2 — результату верить нельзя (код pytest не 0 и не 1,
нет отчёта, тестов 0, часть тестов потеряна или посчитана дважды).
"""

import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPORTS = Path("/reports")
ALLURE = REPORTS / "allure-results"
# Trace не создаём: в нём токен и файлы приложения. --tb=short не печатает аргументы функций,
# среди них бывает состояние входа с токеном, а лог и отчёт в CI публичные.
OPTIONS = ["-p", "no:cacheprovider", "--tracing", "off", "--tb=short"]
NO_TESTS = 5  # код pytest «ничего не отобрано»: с -k у одного из запусков это нормально


class ReportError(Exception):
    """Отчёта нет, или его нельзя прочитать."""


def read_cases(path):
    """Все testcase отчёта. Тест, который упал и в проверке, и в уборке, pytest пишет дважды."""
    if not path.is_file() or path.stat().st_size == 0:
        raise ReportError(f"нет отчёта {path.name}")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise ReportError(f"отчёт {path.name} повреждён: {error}") from None
    cases = {}
    for case in root.iter("testcase"):
        key = (case.get("classname", ""), case.get("name", ""))
        if key in cases:
            cases[key].extend(list(case))
        else:
            cases[key] = case
    return cases


def merge(paths):
    """Сложить отчёты. Возвращает общий отчёт и список проблем, из-за которых он неполный."""
    merged, problems = {}, []
    for path in paths:
        try:
            cases = read_cases(path)
        except ReportError as error:
            problems.append(str(error))
            continue
        twice = merged.keys() & cases.keys()
        if twice:
            problems.append(f"есть в обоих запусках: {sorted('::'.join(key) for key in twice)}")
        merged = cases | merged

    suite = ET.Element("testsuite", name="pytest")
    suite.extend(merged.values())
    for name, tag in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        suite.set(name, str(sum(case.find(tag) is not None for case in merged.values())))
    suite.set("tests", str(len(merged)))
    suite.set("time", f"{sum(float(case.get('time') or 0) for case in merged.values()):.3f}")
    root = ET.Element("testsuites")
    root.append(suite)
    return root, problems


def verdict(codes, root, expected, problems):
    """Код выхода и пояснения к нему. codes — коды pytest, expected — сколько тестов собрано."""
    problems = list(problems)
    cases = list(root.iter("testcase"))
    failed = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    bad_codes = [code for code in codes if code not in (0, 1, NO_TESTS)]
    if bad_codes:
        problems.append(f"неожиданный код pytest: {bad_codes}")
    if not cases:
        problems.append("в отчёте нет тестов")
    elif len(cases) != expected:
        problems.append(f"собрано тестов {expected}, а в отчёте {len(cases)}")
    if (1 in codes) != bool(failed):
        problems.append(f"коды pytest {codes} не сходятся с числом упавших: {len(failed)}")
    if problems:
        return 2, problems
    return (1 if failed else 0), [f"тестов {len(cases)}, упавших {len(failed)}"]


def run_pytest(*options, **kwargs):
    return subprocess.run([sys.executable, "-m", "pytest", *OPTIONS, *options], **kwargs)


def count_tests(args):
    """Сколько тестов должно пройти за оба запуска."""
    # В pytest.ini есть -v, поэтому -q здесь два.
    result = run_pytest("--collect-only", "-qq", *args, capture_output=True, encoding="utf-8")
    found = re.search(r"^(\d+)(?:/\d+)? tests? collected", result.stdout, re.MULTILINE)
    if result.returncode or not found:
        print(result.stdout, result.stderr, flush=True)
        return 0
    return int(found[1])


def save_screenshots(source, target):
    """Только скриншоты упавших тестов: остальное из test-results не публикуем."""
    for file in source.rglob("test-failed-*.png"):
        folder = target / file.parent.name
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(file, folder)


def drop_incomplete_allure(folder, code, expected):
    """Тесты прошли полностью, а результатов Allure меньше — удалить их: отчёт врал бы о числах."""
    found = len(list(folder.glob("*-result.json")))
    if code in (0, 1) and found != expected:
        shutil.rmtree(folder, ignore_errors=True)
        print(f"ci: ПРЕДУПРЕЖДЕНИЕ: результатов Allure {found} из {expected}, отчёта не будет")


def main(args):
    expected = count_tests(args)
    if not expected:
        print("ci: тесты не собраны", flush=True)
        return 2
    runs = {
        "parallel": ["-n", os.getenv("TEST_PROCESSES", "3")],
        "serial": ["-m", "serial"],
    }
    codes, reports = [], []
    for name, options in runs.items():
        print(f"\nci: запуск {name}: {' '.join(options)}", flush=True)
        report = REPORTS / f"junit-{name}.xml"
        output = REPORTS / "test-results" / name
        # Свои параметры — последними: чужой -m не должен подменить отбор.
        files = [f"--junitxml={report}", f"--output={output}", f"--alluredir={ALLURE}"]
        result = run_pytest(*args, *options, *files)
        codes.append(result.returncode)
        reports.append(report)
        save_screenshots(output, REPORTS / "screenshots")

    root, problems = merge(reports)
    ET.ElementTree(root).write(REPORTS / "junit.xml", encoding="utf-8", xml_declaration=True)
    code, notes = verdict(codes, root, expected, problems)
    drop_incomplete_allure(ALLURE, code, expected)
    print(f"\nci: коды pytest {codes}, итог {code}: {'; '.join(notes)}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
