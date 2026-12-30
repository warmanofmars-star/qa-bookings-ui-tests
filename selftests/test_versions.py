"""Версии, записанные в нескольких местах проекта, совпадают. Стенд и сеть не нужны."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UI_TESTS = ".github/workflows/ui-tests.yml"
APP = "qa-bookings-advanced"

# Что записано → файлы и выражения, которые находят в них версию.
PLACES = {
    "Python": {
        "Dockerfile": r"^FROM python:(\d+\.\d+)",
        ".github/workflows/lint.yml": r'python-version: "(\d+\.\d+)',
        "requirements.txt": r"by pip-compile with Python (\S+)",
        "requirements-dev.txt": r"by pip-compile with Python (\S+)",
    },
    "MongoDB": {
        "env/compose.yaml": r"image: mongo:(\S+)",
        "compose.ci.yaml": r"image: mongo:(\S+)",
    },
    "main build": {
        "env/compose.yaml": rf"image: {APP}:\${{APP_TAG:-([^}}]+)",
        "compose.ci.yaml": rf"STAND_IMAGE:-{APP}:([^}}]+)",
        "ci/run.sh": rf"STAND_IMAGE:={APP}:([^}}]+)",
        "Jenkinsfile": rf"STAND_IMAGE = '{APP}:([^']+)",
        UI_TESTS: r"# (\S+)\n +STAND_IMAGE:|- name: (\S+).*\n +suite: stable",
        "ci/telegram_text.py": r'^STABLE, RC = "(\S+) ',
    },
    "rc build": {
        "env/rc.env": r"^APP_TAG=(\S+)",
        "compose.ci.yaml": rf"STAND_RC_IMAGE:-{APP}:([^}}]+)",
        "ci/run.sh": rf"STAND_RC_IMAGE:={APP}:([^}}]+)",
        "Jenkinsfile": rf"STAND_RC_IMAGE = '{APP}:([^']+)",
        UI_TESTS: r"# (\S+)\n +STAND_RC_IMAGE:|- name: (\S+).*\n +suite: rc",
        "ci/telegram_text.py": r'^STABLE, RC = "[^"]+", "([^"]+)',
    },
}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def locked(path):
    """Пакеты и версии из lock-файла."""
    packages = dict(re.findall(r"^([\w.-]+)==([^\s\\;]+)", read(path), re.MULTILINE))
    assert packages, f"no packages found in {path}"
    return packages


def test_ruff_is_the_same_in_hook_and_lock_file():
    hook = re.findall(r"/ruff-pre-commit\n +rev: v(\S+)", read(".pre-commit-config.yaml"))
    lock = locked("requirements-dev.txt")["ruff"]

    assert hook == [lock], (
        f"ruff versions differ: .pre-commit-config.yaml has {hook}, "
        f"requirements-dev.txt has {lock}. "
        f"Set rev: v{lock} for ruff-pre-commit in .pre-commit-config.yaml"
    )


def test_lock_files_have_the_same_versions():
    dev = locked("requirements-dev.txt")
    different = {
        name: f"{version} / {dev.get(name)}"
        for name, version in locked("requirements.txt").items()
        if dev.get(name) != version
    }

    assert not different, f"requirements.txt / requirements-dev.txt differ: {different}"


@pytest.mark.parametrize("name", PLACES)
def test_version_is_the_same_everywhere(name):
    found = {}
    for path, pattern in PLACES[name].items():
        matches = list(re.finditer(pattern, read(path), re.MULTILINE))
        # Строку переписали — проверка не должна молча потерять файл.
        assert matches, f"{name}: no version found in {path}, update PLACES"
        found[path] = {match[match.lastindex] for match in matches}

    assert len(set.union(*found.values())) == 1, f"{name} versions differ: {found}"


def test_each_action_has_one_version():
    versions = {}
    for path in (ROOT / ".github" / "workflows").glob("*.yml"):
        for action, version in re.findall(r"uses: ([^@\s]+)@(\S+)", path.read_text("utf-8")):
            versions.setdefault(action, set()).add(version)

    assert versions, "no actions found in .github/workflows"
    different = {action: found for action, found in versions.items() if len(found) > 1}
    assert not different, f"versions of the same action differ: {different}"
