"""Названия действий для отчёта Allure.

    @step("Открыть раздел «{name}»")
    def open_section(self, name: str): ...

Сам метод не меняется. Шаги пишет tests/allure_report.py, и только с --alluredir.
"""


def step(title):
    """title — название шага, в {скобках} — имена аргументов метода."""

    def remember_title(method):
        method.step_title = title
        return method

    return remember_title
