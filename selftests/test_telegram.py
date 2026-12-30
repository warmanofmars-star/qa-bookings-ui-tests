"""Проверка уведомления в Telegram: текст (ci/telegram_text.py) и отправка (ci/notify_telegram.sh).

В Telegram ничего не уходит: вместо curl — подменный скрипт, прокси указывает в никуда.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RUN_URL = "https://github.com/o/ui/actions/runs/77"
PAGE_URL = "https://o.github.io/ui/"

# --- Текст ---

GREEN_MAIN = {
    "UI_RESULT": "success",
    "STABLE_TESTS": "0",
    "RC_TESTS": "0",
    "STABLE_ALLURE": "0",
    "RC_ALLURE": "0",
    "ALLURE_RESULT": "success",
    "REPORT_READY": "true",
    "MERGE_CODE": "0",
    "PUBLISH_RESULT": "success",
    "PAGE_URL": PAGE_URL,
    "PR_NUMBER": "",
    "PR_TITLE": "",
    "GITHUB_EVENT_NAME": "push",
    "GITHUB_REF": "refs/heads/main",
    "GITHUB_REF_NAME": "main",
    "GITHUB_HEAD_REF": "",
    "GITHUB_SERVER_URL": "https://github.com",
    "GITHUB_REPOSITORY": "o/ui",
    "GITHUB_RUN_ID": "77",
}
NOT_PUBLISHED = {"PUBLISH_RESULT": "skipped", "PAGE_URL": ""}
NO_REPORT = {"ALLURE_RESULT": "failure", "MERGE_CODE": "", **NOT_PUBLISHED}
PULL_REQUEST = {
    "GITHUB_EVENT_NAME": "pull_request",
    "GITHUB_REF": "refs/pull/12/merge",
    "GITHUB_REF_NAME": "12/merge",
    "GITHUB_HEAD_REF": "feature/form",
    "PR_NUMBER": "12",
    "PR_TITLE": "Проверка формы",
    **NOT_PUBLISHED,
}


def junit(passed=0, xfailed=0, failed=0):
    cases = (
        ["<testcase/>"] * passed
        + ['<testcase><skipped type="pytest.xfail"/></testcase>'] * xfailed
        + ['<testcase><failure message="x"/></testcase>'] * failed
    )
    return f"<testsuites><testsuite>{''.join(cases)}</testsuite></testsuites>"


GREEN_STABLE, GREEN_RC = junit(5, 2), junit(4, 3)


@pytest.fixture
def message(tmp_path):
    """Функция: настоящий запуск скрипта, как на раннере. None вместо JUnit — файла нет."""

    def run(changes=None, stable=GREEN_STABLE, rc=GREEN_RC):
        for name, content in (("stable", stable), ("rc", rc)):
            if content is not None:
                (tmp_path / f"junit-{name}.xml").write_text(content, encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "ci/telegram_text.py", str(tmp_path)],
            cwd=ROOT,
            env={**os.environ, **GREEN_MAIN, **(changes or {})},
            capture_output=True,
            encoding="utf-8",
        )
        assert result.returncode == 0, result.stderr
        return result.stdout.rstrip("\n")

    return run


def test_green_main(message):
    assert message() == "\n".join(
        [
            "✅ QA Bookings UI: новых падений нет",
            "Ветка: main",
            "",
            "3.0.0 (gate): passed 5, xfailed 2, failed 0",
            "3.1.0-rc: passed 4, xfailed 3, failed 0",
            "",
            "Отчёт Allure: в артефактах прогона",
            f"Живой отчёт: {PAGE_URL}",
            f"Прогон: {RUN_URL}",
        ]
    )


@pytest.mark.parametrize(
    ("codes", "headline"),
    [
        pytest.param(("1", "0"), "упали тесты: 3.0.0 (gate)", id="stable"),
        pytest.param(("0", "1"), "упали тесты только в 3.1.0-rc", id="only_rc"),
        pytest.param(("1", "1"), "упали тесты: 3.0.0 (gate), 3.1.0-rc", id="both"),
    ],
)
def test_failed_tests(message, codes, headline):
    stable, rc = (junit(4, 2, failed=int(code)) for code in codes)
    changes = {"UI_RESULT": "failure", "STABLE_TESTS": codes[0], "RC_TESTS": codes[1]}

    lines = message(changes, stable, rc).splitlines()

    assert lines[0] == f"❌ QA Bookings UI: {headline}"
    assert lines[3] == f"3.0.0 (gate): passed 4, xfailed 2, failed {codes[0]}"
    assert lines[4] == f"3.1.0-rc: passed 4, xfailed 2, failed {codes[1]}"
    # Упавшие тесты публикации не мешают.
    assert f"Живой отчёт: {PAGE_URL}" in lines


@pytest.mark.parametrize(
    ("code", "reason"),
    [
        pytest.param("2", "код 2", id="code_2"),
        pytest.param("", "тесты не запускались или прерваны", id="no_code"),
    ],
)
def test_infrastructure_failure(message, code, reason):
    changes = {"UI_RESULT": "failure", "STABLE_TESTS": code, "STABLE_ALLURE": "3", **NOT_PUBLISHED}

    # JUnit есть, но верить ему нельзя: чисел в сообщении быть не должно.
    lines = message(changes).splitlines()

    assert lines[0] == "❌ QA Bookings UI: сбой инфраструктуры: 3.0.0 (gate)"
    assert lines[3] == f"3.0.0 (gate): сбой инфраструктуры, результат неизвестен ({reason})"
    assert "Отчёт Allure: неполный, нет всех результатов 3.0.0 (gate)" in lines
    assert "Живой отчёт не обновлён: публикация пропущена, нет полного отчёта" in lines


def test_infrastructure_failure_and_failed_tests(message):
    changes = {"UI_RESULT": "failure", "STABLE_TESTS": "2", "RC_TESTS": "1", **NOT_PUBLISHED}

    text = message(changes, None, junit(4, 0, 1))

    assert "упали тесты: 3.1.0-rc; сбой инфраструктуры: 3.0.0 (gate)" in text.splitlines()[0]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        pytest.param(
            {"UI_RESULT": "failure", "RC_ALLURE": "1", "REPORT_READY": ""},
            "в результатах найдены секреты (3.1.0-rc)",
            id="secrets_in_build",
        ),
        pytest.param({"MERGE_CODE": "1"}, "в результатах найдены секреты", id="secrets_in_merged"),
        pytest.param(
            {"UI_RESULT": "failure", "STABLE_ALLURE": "2", "REPORT_READY": ""},
            "проверка на секреты не выполнена (3.0.0 (gate))",
            id="not_checked",
        ),
        pytest.param(
            {"MERGE_CODE": "2"},
            "результаты не объединены или не проверены на секреты",
            id="not_merged",
        ),
        pytest.param({}, "сбой job Allure report", id="job_failed"),
        pytest.param({"ALLURE_RESULT": "cancelled"}, "job прервана или таймаут", id="timeout"),
        pytest.param({"ALLURE_RESULT": "skipped"}, "job не запускалась", id="skipped"),
    ],
)
def test_report_not_built(message, changes, reason):
    text = message({**NO_REPORT, **changes})

    assert text.splitlines()[0] == f"❌ QA Bookings UI: отчёт Allure не собран, {reason}"
    assert f"Отчёт Allure: не собран, {reason}" in text
    assert PAGE_URL not in text


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        pytest.param({"RC_ALLURE": "3"}, "неполный, нет всех результатов 3.1.0-rc", id="partial"),
        pytest.param(
            {"STABLE_ALLURE": "3", "RC_ALLURE": "3", "REPORT_READY": "", "MERGE_CODE": ""},
            "не собран, тесты не дали результатов",
            id="no_results",
        ),
    ],
)
def test_green_run_without_full_report_is_not_green(message, changes, reason):
    first = message({**NOT_PUBLISHED, **changes}).splitlines()[0]

    assert first.startswith(f"⚠️ QA Bookings UI: тесты прошли, но отчёт Allure {reason}")


@pytest.mark.parametrize(
    ("changes", "mark", "line"),
    [
        pytest.param({"PUBLISH_RESULT": "failure"}, "❌", "сбой публикации", id="failure"),
        pytest.param({"PUBLISH_RESULT": "cancelled"}, "⚠️", "публикация отменена", id="cancelled"),
        pytest.param({"PUBLISH_RESULT": "skipped"}, "⚠️", "публикация пропущена", id="skipped"),
        pytest.param({}, "✅", "на сайте уже отчёт более нового прогона", id="newer_on_site"),
    ],
)
def test_report_not_published(message, changes, mark, line):
    text = message({"PAGE_URL": "", **changes})

    assert text.startswith(mark)
    assert f"\nЖивой отчёт не обновлён: {line}" in text
    assert "Живой отчёт: " not in text


def test_manual_run_on_branch(message):
    text = message(
        {
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REF": "refs/heads/feature/x",
            "GITHUB_REF_NAME": "feature/x",
            **NOT_PUBLISHED,
        }
    )

    assert text.startswith("✅")
    assert "Ветка: feature/x (ручной запуск)" in text
    assert "публикуется только с main" in text


def test_pull_request(message):
    changes = {**PULL_REQUEST, "UI_RESULT": "failure", "RC_TESTS": "1"}
    text = message(changes, rc=junit(4, 0, 1))

    assert text.startswith("❌ QA Bookings UI: упали тесты только в 3.1.0-rc\n")
    assert "\nPR #12: Проверка формы (ветка feature/form)\n" in text


def test_job_failed_after_green_tests(message):
    text = message({"UI_RESULT": "failure"})

    assert text.startswith("❌ QA Bookings UI: тесты прошли, но их job упала на другом шаге\n")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(None, id="no_file"),
        pytest.param("", id="empty_file"),
        pytest.param("<testsuites><test", id="broken"),
        pytest.param("<testsuites/>", id="no_tests"),
        pytest.param(junit(4, 0, failed=1), id="contradicts_code"),
    ],
)
def test_bad_junit(message, content):
    lines = message(stable=content).splitlines()

    assert lines[0] == ("⚠️ QA Bookings UI: тесты прошли, но нет отчёта JUnit: 3.0.0 (gate)")
    assert lines[3] == "3.0.0 (gate): прошли, чисел нет (отчёт JUnit не получен или повреждён)"
    assert lines[4] == "3.1.0-rc: passed 4, xfailed 3, failed 0"


def test_bad_junit_with_failed_tests(message):
    changes = {"UI_RESULT": "failure", "STABLE_TESTS": "1"}
    lines = message(changes, stable=None).splitlines()

    assert lines[0] == "❌ QA Bookings UI: упали тесты: 3.0.0 (gate)"
    assert lines[3].startswith("3.0.0 (gate): есть упавшие, чисел нет")


def test_long_text_fits_telegram(message):
    long = {"PR_TITLE": "🔥 длинное\nназвание " * 500, "GITHUB_HEAD_REF": "ветка" * 500}
    broken = {"UI_RESULT": "failure", "STABLE_TESTS": "2", "RC_TESTS": "1", "RC_ALLURE": "1"}
    text = message({**PULL_REQUEST, **NO_REPORT, **broken, **long}, rc=None)

    # Telegram считает символы в UTF-16: эмодзи — это два.
    assert len(text.encode("utf-16-le")) // 2 <= 4096
    assert "PR #12: 🔥 длинное название 🔥" in text
    assert text.endswith(f"Прогон: {RUN_URL}")


# --- Отправка ---

TOKEN = "123456:FAKE-token_for-selftests"
CHAT = "-100200300"
TEXT = "❌ QA Bookings UI: «проверка» 100%\nвторая строка $HOME `id`"
OK = '{"ok":true,"result":{}}\n200'

# Подменный curl: записывает аргументы и stdin, отвечает из окружения.
FAKE_CURL = """#!/bin/sh
dir=${0%/*}
printf '%s\\n' "$@" >> "$dir/args"
cat > "$dir/stdin"
printf '%s' "$FAKE_RESPONSE"
exit "$FAKE_CODE"
"""
# Остальные программы работают как обычно, но их аргументы тоже записываются.
RECORDER = """#!/bin/sh
printf '%s\\n' "$@" >> "${0%/*}/args"
PATH=${PATH#*:}
exec NAME "$@"
"""


def find_sh():
    """sh из PATH, в Windows — ещё и из Git: его папки bin в PATH обычно нет."""
    found = shutil.which("sh")
    git = shutil.which("git")
    if not found and git:
        for folder in Path(git).resolve().parents:
            if (folder / "bin" / "sh.exe").is_file():
                return str(folder / "bin" / "sh.exe")
    return found


@pytest.fixture
def send(tmp_path):
    """Функция: запустить скрипт с подменным curl. Возвращает вывод, аргументы и stdin curl."""
    sh = find_sh()
    if not sh:
        # Не skip: иначе отправка молча осталась бы непроверенной.
        pytest.fail("sh не найден: ci/notify_telegram.sh не проверен. В Windows нужен Git")
    tools = {"curl": FAKE_CURL}
    tools |= {name: RECORDER.replace("NAME", name) for name in ("sed", "tr", "grep")}
    for name, body in tools.items():
        (tmp_path / name).write_text(body, encoding="utf-8", newline="\n")
        (tmp_path / name).chmod(0o755)

    def run(response=OK, code=0, trace=False, **changes):
        env = {key: value for key, value in os.environ.items() if key != "GITHUB_ACTIONS"}
        # Если подмена не сработает, настоящий curl никуда не дойдёт.
        env |= dict.fromkeys(("https_proxy", "HTTPS_PROXY"), "http://127.0.0.1:9")
        env |= {"no_proxy": "", "NO_PROXY": ""}
        env |= {"TG_BOT_TOKEN": TOKEN, "TG_CHAT_ID": CHAT, "TG_TEXT": TEXT}
        env |= {"FAKE_RESPONSE": response, "FAKE_CODE": str(code), **changes}
        # PATH меняется внутри sh: sh из Git для Windows сам ставит свои папки первыми.
        start = 'PATH="$(cd "$1" && pwd):$PATH:/usr/bin:/bin"; export PATH; shift; exec sh "$@"'
        flags = ["-x"] if trace else []
        result = subprocess.run(
            [sh, "-c", start, "sh", tmp_path.as_posix(), *flags, "ci/notify_telegram.sh"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            encoding="utf-8",
        )
        args, stdin = (
            path.read_text(encoding="utf-8") if path.exists() else ""
            for path in (tmp_path / "args", tmp_path / "stdin")
        )
        output = result.stdout + result.stderr
        # Верно для любого исхода.
        assert result.returncode == 0, output
        assert TOKEN not in output
        assert TOKEN not in args
        return output.strip(), args, stdin

    return run


@pytest.mark.parametrize("trace", [False, True], ids=["plain", "sh_x"])
def test_message_is_sent(send, trace):
    output, args, stdin = send(trace=trace)

    assert "telegram: уведомление отправлено" in output.splitlines()
    assert f"text={TEXT}\n" in args
    assert CHAT not in args
    assert stdin == (
        f'url = "https://api.telegram.org/bot{TOKEN}/sendMessage"\n'
        f'data-urlencode = "chat_id={CHAT}"\n'
    )


@pytest.mark.parametrize(
    ("response", "code", "expected"),
    [
        pytest.param(
            '{"ok":false,"error_code":400,"description":"Bad Request: chat not found"}\n400',
            0,
            "HTTP 400, код выхода curl 0, ответ Telegram: Bad Request: chat not found",
            id="refused",
        ),
        pytest.param(
            "\n000", 6, "HTTP 000, код выхода curl 6, ответ Telegram: нет описания", id="no_network"
        ),
        pytest.param("", 28, "HTTP 000, код выхода curl 28", id="empty_answer"),
        pytest.param("<html>proxy</html>\n200", 0, "HTTP 200", id="not_telegram"),
        pytest.param(
            f'{{"ok":false,"description":"bad {TOKEN}"}}\n404', 0, "подробности скрыты", id="token"
        ),
    ],
)
def test_failed_sending_is_a_warning(send, response, code, expected):
    output, args, _ = send(response, code)

    assert args, "подменный curl не вызван"
    assert output.startswith("telegram: ПРЕДУПРЕЖДЕНИЕ: ")
    assert expected in output
    assert len(output.splitlines()) == 1


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        pytest.param(
            {"TG_BOT_TOKEN": "", "TG_CHAT_ID": ""}, "не заданы TG_BOT_TOKEN и TG_CHAT_ID", id="both"
        ),
        pytest.param({"TG_BOT_TOKEN": ""}, "не задан TG_BOT_TOKEN", id="token"),
        pytest.param({"TG_CHAT_ID": ""}, "не задан TG_CHAT_ID", id="chat"),
        pytest.param({"TG_TEXT": ""}, "пустой текст", id="text"),
        pytest.param({"TG_BOT_TOKEN": f"{TOKEN}\n"}, "в TG_BOT_TOKEN лишние", id="bad_token"),
        pytest.param({"TG_CHAT_ID": f'{CHAT}"'}, "в TG_CHAT_ID лишние", id="bad_chat"),
    ],
)
def test_nothing_is_sent_without_settings(send, changes, expected):
    output, args, _ = send(**changes)

    assert f"уведомление пропущено: {expected}" in output
    assert args == ""


def test_warning_is_annotation_in_github_actions(send):
    response = '{"ok":false,"description":"100% wrong"}\n400'
    output, _, _ = send(response, GITHUB_ACTIONS="true")

    assert output.startswith("::warning title=Telegram::уведомление не отправлено: HTTP 400")
    assert output.endswith("100%25 wrong")
