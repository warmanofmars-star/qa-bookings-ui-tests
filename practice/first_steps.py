"""Playwright без pytest: Browser -> BrowserContext -> Page.

Демонстрация преподавателя. Запуск из корня проекта:
    python practice/first_steps.py
"""
import os
import sys

from playwright.sync_api import sync_playwright

# тот же адрес, что и у тестов: переменная BASE_URL или порт 8091
URL = os.getenv("BASE_URL", "http://localhost:8091")

# Какой браузер открыть с окном. На Windows берём установленный Edge (движок
# Chromium): Smart App Control может блокировать оконный Chromium из Playwright.
# На Mac None - Chromium, скачанный Playwright.
CHANNEL = "msedge" if sys.platform == "win32" else None

# sync_playwright() запускает Playwright и сам закрывает его после блока with
with sync_playwright() as playwright:
    # Browser: один запущенный браузер. headless=False - с окном,
    # slow_mo - пауза в миллисекундах перед каждым действием, чтобы было видно
    browser = playwright.chromium.launch(
        channel=CHANNEL, headless=False, slow_mo=700
    )

    # BrowserContext: отдельный "чистый профиль" внутри браузера:
    # свои cookies и localStorage
    anna_context = browser.new_context()
    guest_context = browser.new_context()

    # Page: вкладка внутри контекста
    anna = anna_context.new_page()
    guest = guest_context.new_page()

    anna.goto(URL)
    anna.get_by_test_id("login-email").fill("anna@qabookings.test")
    anna.get_by_test_id("login-password").fill("Anna123!")
    anna.get_by_test_id("login-submit").click()
    anna.get_by_test_id("user-name").wait_for()

    guest.goto(URL)
    guest.get_by_test_id("login-form").wait_for()

    print("Anna вошла:", anna.get_by_test_id("user-name").inner_text())
    print("Гость видит форму входа:", guest.get_by_test_id("login-form").is_visible())

    input("Два окна, два разных пользователя. Нажмите Enter, чтобы закрыть...")
    browser.close()
