"""Страница входа."""

from playwright.sync_api import Page

from pages.registration_page import RegistrationPage
from pages.step import step


class LoginPage:
    def __init__(self, page: Page):
        self.page = page
        self.heading = page.get_by_role("heading", name="Добро пожаловать")
        self.form = page.get_by_test_id("login-form")
        # Поля ищем внутри формы: «Email» и «Пароль» есть и в скрытой форме регистрации.
        self.email = self.form.get_by_label("Email")
        self.password = self.form.get_by_label("Пароль")
        self.submit_button = self.form.get_by_role("button", name="Войти")
        self.error = page.get_by_test_id("login-error")
        self.registration_tab = page.get_by_role("button", name="Регистрация", exact=True)

    @step("Открыть приложение")
    def open(self):
        self.page.goto("/")

    @step("Войти как {email}")
    def login(self, email: str, password: str):
        self.email.fill(email)
        self.password.fill(password)
        self.submit_button.click()

    @step("Открыть форму регистрации")
    def open_registration(self) -> RegistrationPage:
        self.registration_tab.click()
        return RegistrationPage(self.page)
