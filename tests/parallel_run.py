"""Плагин pytest для параллельного запуска (-n): маркер serial, предел процессов, test-results.

Тест с маркером serial зависит от всех броней стенда. С -n он не запускается, а в конце
печатается, как его запустить. Без -n плагин ничего не меняет.
"""

import shutil

import pytest

from data.builders import MAX_PROCESSES

SERIAL_TESTS = pytest.StashKey[int]()


def pytest_configure(config):
    processes = len(config.getoption("tx", None) or [])  # каждый элемент tx — один процесс
    if hasattr(config, "workerinput") or not processes:
        return
    if processes > MAX_PROCESSES:
        raise pytest.UsageError(
            f"-n: at most {MAX_PROCESSES} processes, there are not enough date windows for more "
            "(docs/development.md)"
        )
    output = config.getoption("--output", None)
    if output and not config.option.collectonly:
        # Один раз и до запуска процессов: иначе они удаляли бы trace друг друга.
        shutil.rmtree(output, ignore_errors=True)


# trylast: к этому моменту -k и -m уже отобрали тесты, и в счёт идут только нужные.
@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    if not hasattr(config, "workerinput"):  # есть только у процессов xdist
        return
    serial = [item for item in items if item.get_closest_marker("serial")]
    config.workeroutput["serial_tests"] = len(serial)
    if serial:
        config.hook.pytest_deselected(items=serial)
        items[:] = [item for item in items if item not in serial]


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node):
    # Каждый процесс собирает все тесты, поэтому число у всех одно. Упавший его не сообщит.
    output = getattr(node, "workeroutput", {})
    if "serial_tests" in output:
        node.config.stash[SERIAL_TESTS] = output["serial_tests"]


def pytest_terminal_summary(terminalreporter, config):
    count = config.stash.get(SERIAL_TESTS, 0)
    if count:
        terminalreporter.write_sep("=", "serial")
        terminalreporter.write_line(
            f"serial tests not run with -n: {count}. Run them now: python -m pytest -m serial"
        )
