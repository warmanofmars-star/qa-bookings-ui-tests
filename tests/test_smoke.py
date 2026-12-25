"""Проверка подготовки компьютера: браузер запускается, приложение открывается."""

from playwright.sync_api import Page, expect


def test_application_opens(page: Page):
    page.goto("/")

    expect(page.get_by_test_id("login-form")).to_be_visible()
