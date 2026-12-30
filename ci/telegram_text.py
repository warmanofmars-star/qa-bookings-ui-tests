"""Текст уведомления в Telegram о прогоне ui-tests (job notify в ui-tests.yml).

    python3 ci/telegram_text.py reports > telegram.txt

В папке — junit-stable.xml и junit-rc.xml из артефактов прогона. Остальное в окружении:
результаты и outputs других job (список — в шаге «Текст сообщения»), PR_NUMBER, PR_TITLE
и стандартные GITHUB_*. Отправляет текст ci/notify_telegram.sh.
Только стандартная библиотека, как в junit_summary.py.

Заголовок: ❌ — что-то упало; ⚠️ — тесты прошли, но отчёт или его публикация не в порядке;
✅ — обе сборки прошли и отчёт в порядке.
"""

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from junit_summary import collect

TITLE = "QA Bookings UI"
STABLE, RC = "3.0.0 (gate)", "3.1.0-rc"
# Сборка, её отчёт, переменные с кодами ci/run.sh: тесты и проверка на секреты.
BUILDS = [
    (STABLE, "junit-stable.xml", "STABLE_TESTS", "STABLE_ALLURE"),
    (RC, "junit-rc.xml", "RC_TESTS", "RC_ALLURE"),
]
# Чужой текст (название PR, ветка) обрезаем: предел Telegram — 4096 символов на сообщение.
MAX_FIELD = 200


def short(text):
    text = " ".join(text.split())
    return text if len(text) <= MAX_FIELD else text[: MAX_FIELD - 1] + "…"


def read_counts(report, code):
    """Счётчики из JUnit; None — отчёта нет, он повреждён, пуст или не сходится с кодом тестов."""
    try:
        counts = collect(ET.parse(report).getroot())[0]
    except (OSError, ET.ParseError):
        return None
    if not counts or (counts["failed"] > 0) != (code == "1"):
        return None
    return counts


def build_line(name, code, counts):
    if code not in ("0", "1"):
        # Числа не показываем, даже если JUnit есть: он неполный или от прошлой попытки.
        reason = f"код {code}" if code else "тесты не запускались или прерваны"
        return f"{name}: сбой инфраструктуры, результат неизвестен ({reason})"
    if counts is None:
        outcome = "прошли" if code == "0" else "есть упавшие"
        return f"{name}: {outcome}, чисел нет (отчёт JUnit не получен или повреждён)"
    keys = ["passed", "xfailed", "failed"] + ["skipped"] * bool(counts["skipped"])
    return f"{name}: " + ", ".join(f"{key} {counts[key]}" for key in keys)


def source_line(env):
    if env.get("GITHUB_EVENT_NAME") == "pull_request":
        branch = short(env.get("GITHUB_HEAD_REF", ""))
        return f"PR #{env.get('PR_NUMBER', '')}: {short(env.get('PR_TITLE', ''))} (ветка {branch})"
    manual = env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    branch = short(env.get("GITHUB_REF_NAME", ""))
    return f"Ветка: {branch}" + (" (ручной запуск)" if manual else "")


def tests_problems(env, codes):
    """Что не так с тестами — для заголовка."""
    failed = [name for name, code in codes.items() if code == "1"]
    broken = [name for name, code in codes.items() if code not in ("0", "1")]
    problems = []
    if failed == [RC] and not broken:
        problems.append(f"упали тесты только в {RC}")
    elif failed:
        problems.append(f"упали тесты: {', '.join(failed)}")
    if broken:
        problems.append(f"сбой инфраструктуры: {', '.join(broken)}")
    # Секреты и сбой их проверки тоже красят job тестов, о них скажет report_state.
    checks = [env.get(key, "") for *_, key in BUILDS]
    if not problems and env.get("UI_RESULT") != "success" and set(checks) <= {"", "0", "3"}:
        problems.append("тесты прошли, но их job упала на другом шаге")
    return problems


def report_state(env, codes):
    """Отчёт Allure: (уровень, текст). Уровень: ok, warn или fail."""
    checks = {name: env.get(key, "") for name, _, _, key in BUILDS}
    secrets = [name for name, check in checks.items() if check == "1"]
    unchecked = [name for name, check in checks.items() if check not in ("", "0", "1", "3")]
    merged = env.get("MERGE_CODE", "")
    result = env.get("ALLURE_RESULT", "")
    if secrets or merged == "1":
        where = f" ({', '.join(secrets)})" if secrets else ""
        return "fail", f"не собран, в результатах найдены секреты{where}"
    if unchecked:
        return "fail", f"не собран, проверка на секреты не выполнена ({', '.join(unchecked)})"
    if merged not in ("", "0"):
        return "fail", "не собран, результаты не объединены или не проверены на секреты"
    if result != "success":
        reasons = {"failure": "сбой job Allure report", "cancelled": "job прервана или таймаут"}
        return "fail", f"не собран, {reasons.get(result, 'job не запускалась')}"
    if env.get("REPORT_READY") != "true":
        return "warn", "не собран, тесты не дали результатов"
    partial = [n for n, check in checks.items() if check != "0" or codes[n] not in ("0", "1")]
    if partial:
        return "warn", f"неполный, нет всех результатов {', '.join(partial)}"
    return "ok", "в артефактах прогона"


def publish_state(env):
    """Живой отчёт: (уровень, строка сообщения)."""
    result, url = env.get("PUBLISH_RESULT", ""), env.get("PAGE_URL", "")
    if result == "success" and url:
        return "ok", f"Живой отчёт: {url}"
    if result == "success":
        # Единственный случай без адреса: job сама пропустила публикацию.
        return "ok", "Живой отчёт не обновлён: на сайте уже отчёт более нового прогона"
    if result == "failure":
        return "fail", "Живой отчёт не обновлён: сбой публикации"
    if result == "cancelled":
        return "warn", "Живой отчёт не обновлён: публикация отменена (новый прогон или таймаут)"
    if env.get("GITHUB_REF") != "refs/heads/main":
        return "ok", "Живой отчёт не обновлялся: публикуется только с main"
    return "warn", "Живой отчёт не обновлён: публикация пропущена, нет полного отчёта"


def headline(env, codes, no_counts, report, publish):
    fails, warnings = tests_problems(env, codes), []
    if no_counts:
        warnings.append(f"нет отчёта JUnit: {', '.join(no_counts)}")
    levels = {"ok": [], "warn": warnings, "fail": fails}
    levels[report[0]].append(f"отчёт Allure {report[1]}")
    levels[publish[0]].append(publish[1][0].lower() + publish[1][1:])
    if fails:
        return f"❌ {TITLE}: {'; '.join(fails)}"
    if warnings:
        return f"⚠️ {TITLE}: тесты прошли, но {'; '.join(warnings)}"
    return f"✅ {TITLE}: новых падений нет"


def render(reports, env):
    codes, lines, no_counts = {}, [], []
    for name, report, key, _ in BUILDS:
        code = env.get(key, "")
        if not code and env.get("UI_RESULT") == "success":
            code = "0"  # job зелёная — тесты прошли, даже если output не дошёл
        counts = read_counts(reports / report, code)
        if code in ("0", "1") and counts is None:
            no_counts.append(name)
        codes[name] = code
        lines.append(build_line(name, code, counts))

    report, publish = report_state(env, codes), publish_state(env)
    run_url = "{GITHUB_SERVER_URL}/{GITHUB_REPOSITORY}/actions/runs/{GITHUB_RUN_ID}".format(**env)
    return "\n".join(
        [
            headline(env, codes, no_counts, report, publish),
            source_line(env),
            "",
            *lines,
            "",
            f"Отчёт Allure: {report[1]}",
            publish[1],
            f"Прогон: {run_url}",
        ]
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(render(Path(sys.argv[1]), os.environ))
