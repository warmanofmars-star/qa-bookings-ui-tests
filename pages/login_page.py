"""Страница входа."""

from playwright.sync_api import Page

from pages.registration_page import RegistrationPage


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

    def open(self):
        self.page.goto("/")

    def login(self, email: str, password: str):
        self.email.fill(email)
        self.password.fill(password)
        self.submit_button.click()

    def open_registration(self) -> RegistrationPage:
        self.registration_tab.click()
        return RegistrationPage(self.page)
