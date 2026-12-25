"""Готовый вход: тесты начинают работу уже внутри приложения, без формы."""

import pytest
from playwright.sync_api import Page, expect

from config import ADMIN, USER
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage


# Страница выбирается по имени фикстуры, и плагин не видит, что тесту нужен браузер.
# Без browser_name браузер перезапустился бы, и вход выполнялся бы повторно.
@pytest.mark.br("BR-08", "§2")
@pytest.mark.usefixtures("browser_name")
@pytest.mark.parametrize(
    "page_fixture,user,role,scope",
    [
        ("user_page", USER, "user", "Видны только ваши бронирования."),
        (
            "admin_page",
            ADMIN,
            "admin",
            "Вы администратор: видны бронирования всех пользователей.",
        ),
    ],
    ids=["user", "admin"],
)
def test_session_matches_role(request, page_fixture, user, role, scope):
    page = request.getfixturevalue(page_fixture)
    header = Header(page)

    expect(header.user_name).to_have_text(user["name"])
    # Роль в шапке показана вместе с email: «user · anna@qabookings.test».
    expect(header.user_role).to_have_text(f"{role} · {user['email']}")
    expect(BookingsPage(page).scope).to_have_text(scope)
    expect(LoginPage(page).form).to_be_hidden()


@pytest.mark.br("§8")
def test_user_stays_logged_in_after_reload(user_page: Page):
    header = Header(user_page)
    expect(header.user_name).to_have_text(USER["name"])

    user_page.reload()

    expect(header.user_name).to_have_text(USER["name"])
    expect(BookingsPage(user_page).heading).to_be_visible()
    expect(LoginPage(user_page).form).to_be_hidden()
