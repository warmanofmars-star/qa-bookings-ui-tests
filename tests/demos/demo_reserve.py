"""RESERVE занятия 1. Обычный прогон этот файл не собирает.

    python -m pytest tests/demos/demo_reserve.py
"""
import re

from playwright.sync_api import Page, expect


def test_swagger_opens_in_new_tab(page: Page):
    page.goto("/")

    # новая вкладка: сначала начинаем ждать, потом кликаем
    with page.expect_popup() as popup_info:
        page.get_by_role("link", name="API Documentation · Swagger").click()

    swagger = popup_info.value
    expect(swagger).to_have_url(re.compile("/api-docs/$"))
    expect(page.get_by_test_id("login-form")).to_be_visible()
