import pytest

pytest_plugins = ["pytester"]

# От них зависит вывод pytest: на CI он печатает полный diff, а цвета добавляют коды в текст.
OUTPUT_VARIABLES = ("CI", "BUILD_NUMBER", "PY_COLORS", "FORCE_COLOR", "NO_COLOR")


@pytest.fixture(autouse=True)
def same_output_everywhere(monkeypatch):
    """Вложенный pytest печатает одинаково на компьютере и на CI."""
    for name in OUTPUT_VARIABLES:
        monkeypatch.delenv(name, raising=False)
