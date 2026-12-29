"""Форма регистрации: вкладка рядом с формой входа."""

from playwright.sync_api import Page

from pages.step import step


class RegistrationPage:
    def __init__(self, page: Page):
        self.page = page
        self.form = page.get_by_test_id("register-form")
        # Ключи — имена полей в API: так поля названы и в данных теста, и в тексте ошибки.
        self.fields = {
            "name": self.form.get_by_label("Имя"),
            "email": self.form.get_by_label("Email"),
            "password": self.form.get_by_label("Пароль"),
        }
        self.submit_button = self.form.get_by_role("button", name="Зарегистрироваться")
        self.error = page.get_by_test_id("register-error")
        self.login_tab = page.get_by_role("button", name="Вход", exact=True)

    @step("Заполнить форму регистрации")
    def fill(self, data: dict):
        """Заполнить поля из data, остальные не трогать."""
        for name, value in data.items():
            self.fields[name].fill(value)

    @step("Отправить форму регистрации")
    def submit(self):
        self.submit_button.click()

    @step("Зарегистрироваться")
    def register(self, data: dict):
        self.fill(data)
        self.submit()

    @step("Вернуться к форме входа")
    def open_login(self):
        self.login_tab.click()
