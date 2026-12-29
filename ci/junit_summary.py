"""Сводка отчёта JUnit в Markdown для страницы прогона GitHub Actions.

    python3 ci/junit_summary.py reports/junit-stable.xml --build "3.0.0 (gate)" --exit-code 0

Только стандартная библиотека: на раннере зависимости не ставим.
Нет отчёта или он повреждён — так и пишем, а не «0 упавших».
Код выхода всегда 0: цвет job задаёт шаг с тестами.
"""

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

EXIT_CODES = {
    "0": "новых падений нет",
    "1": "есть упавшие тесты",
    "2": "сбой инфраструктуры, результат неполный: см. лог шага с тестами",
}
MAX_LISTED = 50
MAX_MESSAGE = 200
# Цвета терминала: в XML pytest пишет символ ESC как #x1B.
ANSI_COLORS = re.compile(r"(?:\x1b|#x1B)\[[0-9;]*m")
# Причина xfailed из tests/known_defects.py; их может быть несколько через «; ».
KNOWN_DEFECT = re.compile(r"known defect (\S+): (.+?) \((https://[^\s)]+)\)(?:; |$)")


def code_span(text):
    """Текст в `...`: обратные кавычки и переводы строк сломали бы Markdown."""
    return "`" + " ".join(text.replace("`", "'").split()) + "`"


def first_line(text):
    lines = ANSI_COLORS.sub("", text or "").strip().splitlines()
    line = lines[0].strip() if lines else ""
    return line if len(line) <= MAX_MESSAGE else line[: MAX_MESSAGE - 1] + "…"


def collect(root):
    """Счётчики, упавшие тесты и известные дефекты — по элементам testcase."""
    counts, failed, defects = Counter(), [], Counter()
    for case in root.iter("testcase"):
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        skipped = case.find("skipped")
        if problem is not None:
            counts["failed"] += 1
            name = "::".join(filter(None, (case.get("classname"), case.get("name"))))
            failed.append((name, first_line(problem.get("message") or problem.text)))
        elif skipped is None:
            counts["passed"] += 1
        elif skipped.get("type") == "pytest.xfail":
            counts["xfailed"] += 1
            defects.update(KNOWN_DEFECT.findall(skipped.get("message", "")))
        else:
            counts["skipped"] += 1
    return counts, failed, defects


def render(report, build, exit_code):
    out = [f"### UI-тесты: {build}", ""]
    if exit_code:
        meaning = EXIT_CODES.get(exit_code, "неожиданный код")
        out += [f"Итог `ci/run.sh`: код {exit_code} — {meaning}.", ""]

    unknown = "Результат неизвестен, см. лог job."
    if not report.is_file() or report.stat().st_size == 0:
        return [*out, f"**Отчёта нет** (`{report.as_posix()}`). {unknown}"]
    try:
        root = ET.parse(report).getroot()
    except ET.ParseError as error:
        return [*out, f"**Отчёт повреждён** (`{report.as_posix()}`): {error}. {unknown}"]
    counts, failed, defects = collect(root)
    if not counts:
        return [*out, f"**В отчёте нет тестов** (`{report.as_posix()}`). {unknown}"]

    out += [
        "| всего | passed | failed | xfailed | skipped |",
        "|---:|---:|---:|---:|---:|",
        f"| {counts.total()} | {counts['passed']} | {counts['failed']} "
        f"| {counts['xfailed']} | {counts['skipped']} |",
        "",
    ]
    if failed:
        out += [f"**Упавшие тесты ({len(failed)}):**", ""]
        for name, message in failed[:MAX_LISTED]:
            out.append(f"- {code_span(name)}" + (f" — {code_span(message)}" if message else ""))
        if len(failed) > MAX_LISTED:
            out.append(f"- … и ещё {len(failed) - MAX_LISTED}: полный список в артефакте JUnit")
    else:
        out.append("Упавших тестов нет.")
    if defects:
        out += ["", "**Известные дефекты:**", "", "| Дефект | Суть | Тестов |", "|---|---|---:|"]
        for (issue, title, url), number in sorted(defects.items(), key=sort_key):
            title = title.replace("|", "\\|")
            out.append(f"| [{issue}]({url}) | {title} | {number} |")
    return out


def sort_key(item):
    """ui#6 раньше ui#16: номер сравнивается как число."""
    project, _, number = item[0][0].partition("#")
    return project, int(number) if number.isdigit() else 0, item[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path, help="путь к отчёту JUnit")
    parser.add_argument("--build", required=True, help="сборка, например «3.0.0 (gate)»")
    parser.add_argument("--exit-code", default="", help="код ci/run.sh")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(render(args.report, args.build, args.exit_code)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
