import pytest
from playwright.sync_api import Page

from config import ADMIN, BASE_URL, USER
from pages.header import Header
from pages.login_page import LoginPage


@pytest.fixture(scope="session")
def base_url():
    """pytest-playwright берёт отсюда адрес: page.goto("/") открывает приложение."""
    return BASE_URL


@pytest.fixture
def login_page(page: Page):
    """Открытая страница входа."""
    login_page = LoginPage(page)
    login_page.open()
    return login_page


def log_in_and_get_state(browser, context_args, user):
    """Войти через форму в отдельном контексте и вернуть его состояние (в нём токен)."""
    context = browser.new_context(**context_args)
    try:
        page = context.new_page()
        login_page = LoginPage(page)
        login_page.open()
        login_page.login(user["email"], user["password"])
        # Имя в шапке — признак, что вход завершён и токен сохранён.
        Header(page).user_name.filter(has_text=user["name"]).wait_for()
        return context.storage_state()
    finally:
        context.close()


# Вход выполняется один раз за прогон и только для той роли, которую запросил тест.
# Состояние хранится в памяти: токен не должен попасть в файл.
@pytest.fixture(scope="session")
def user_state(browser, browser_context_args):
    return log_in_and_get_state(browser, browser_context_args, USER)


@pytest.fixture(scope="session")
def admin_state(browser, browser_context_args):
    return log_in_and_get_state(browser, browser_context_args, ADMIN)


def open_app(new_context, state):
    """Открыть приложение в новом контексте с готовым входом."""
    page = new_context(storage_state=state).new_page()
    page.goto("/")
    return page


@pytest.fixture
def user_page(new_context, user_state):
    """Открытое приложение, вошёл обычный пользователь."""
    return open_app(new_context, user_state)


@pytest.fixture
def admin_page(new_context, admin_state):
    """Открытое приложение, вошёл администратор."""
    return open_app(new_context, admin_state)
