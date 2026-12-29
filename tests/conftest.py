import re
import shutil
import uuid

import pytest
from playwright.sync_api import Page
from pymongo import MongoClient

from api.bookings_api import BookingsApi, database_name, register_if_missing
from config import ADMIN, BASE_URL, MONGO_DB, MONGO_URL, OTHER_USER, USER, WORKER
from data.builders import booking_data, user_data
from db.users_db import UsersDb
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.login_page import LoginPage

# Реестр известных дефектов (tests/known_defects.yaml), параллельный запуск и отчёт Allure.
pytest_plugins = ["known_defects", "parallel_run", "allure_report"]


def pytest_report_header():
    """В начале прогона видно, какой стенд проверяется."""
    return f"stand: {BASE_URL}, database {MONGO_DB}"


@pytest.fixture(scope="session")
def base_url():
    """pytest-playwright берёт отсюда адрес: page.goto("/") открывает приложение."""
    return BASE_URL


@pytest.fixture(scope="session", autouse=True)
def process_users():
    """При параллельном запуске у процесса свои пользователи, они остаются и на будущее."""
    if WORKER:
        for user in (USER, OTHER_USER):
            register_if_missing(BASE_URL, user)


@pytest.fixture(scope="session", autouse=True)
def delete_output_dir(pytestconfig):
    """Замена фикстуры pytest-playwright: с -n папку очищает главный процесс (parallel_run.py)."""
    if not WORKER:
        shutil.rmtree(pytestconfig.getoption("--output"), ignore_errors=True)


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
    """Готовый вход обычного пользователя."""
    return log_in_and_get_state(browser, browser_context_args, USER)


@pytest.fixture(scope="session")
def admin_state(browser, browser_context_args):
    """Готовый вход администратора."""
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


@pytest.fixture
def bookings_page(booking_tag, user_page):
    """Раздел «Бронирования», вошёл обычный пользователь.

    booking_tag стоит первым, чтобы уборка шла после закрытия страницы.
    """
    return BookingsPage(user_page)


@pytest.fixture
def open_bookings(request, booking_tag, new_context):
    """Функция: открыть «Бронирования» от имени USER или ADMIN.

    Нужна, когда бронь должна появиться раньше страницы или в тесте две роли.
    ADMIN видит брони всех процессов, и своя может уйти с первой страницы. Поэтому строки
    в его таблице ищите только с поиском по метке: open_bookings(ADMIN, search=booking_tag).
    booking_tag стоит перед new_context, чтобы уборка шла после закрытия страниц.
    """
    states = {USER["email"]: "user_state", ADMIN["email"]: "admin_state"}

    def open_as(user, search=None):
        state = request.getfixturevalue(states[user["email"]])
        bookings_page = BookingsPage(open_app(new_context, state))
        if search:
            # Ждём ответ, а не только запрос: иначе он придёт во время следующего действия теста.
            with bookings_page.page.expect_response(re.compile(r"/api/bookings\?(.*&)?name=")):
                bookings_page.filter_by({"name": search})
        return bookings_page

    return open_as


@pytest.fixture(scope="session")
def api_as(base_url):
    """Клиент API от нужного пользователя: api_as(USER). Вход — один раз за прогон."""
    clients = {}

    def get_client(user):
        if user["email"] not in clients:
            clients[user["email"]] = BookingsApi(base_url, user)
        return clients[user["email"]]

    return get_client


def find_by_tag(api, tag):
    return [item for item in api.last_bookings() if tag in item["name"] or tag in item["email"]]


def tagged_bookings(api, tag):
    """Брони с меткой для сверки. Если в списке нет createdAt, оно читается из самой брони.

    Из ответа по id берётся только это поле, остальные сверяются такими, какими пришли в списке.
    Дефекты сервера api#13 (в списке нет createdAt) и api#1 (по id цена строкой) описаны в
    docs/development.md. Сам дефект api#13 ловит test_creation_time_is_shown.
    """
    bookings = find_by_tag(api, tag)
    for booking in bookings:
        if "createdAt" not in booking:
            booking["createdAt"] = api.created_at(booking["id"])
    return bookings


def tag_with_cleanup(admin_api):
    """Для фикстур с меткой: выдать уникальную метку, а в конце удалить все брони с ней."""
    tag = f"ui-{uuid.uuid4().hex[:10]}"
    yield tag

    errors = []
    for booking in find_by_tag(admin_api, tag):
        try:
            admin_api.delete(booking["id"])
        except Exception as error:  # остальные брони всё равно нужно удалить
            errors.append(f"{booking['id']}: {error}")
    if errors:
        pytest.fail(f"Уборка: не удалены брони с меткой {tag}:\n" + "\n".join(errors))


@pytest.fixture
def booking_tag(api_as):
    """Уникальная метка теста. После теста, даже упавшего, все брони с ней удаляются."""
    yield from tag_with_cleanup(api_as(ADMIN))


@pytest.fixture(scope="module")
def module_booking_tag(api_as):
    """Метка общего набора броней модуля. Уборка — после последнего теста модуля.

    Набор создаёт другая фикстура: если она упадёт на середине, уборка всё равно выполнится.
    """
    yield from tag_with_cleanup(api_as(ADMIN))


@pytest.fixture
def new_booking(booking_tag):
    """Фабрика данных брони с меткой теста: new_booking(), new_booking(slot, guests=2)."""

    def build(slot=None, **changes):
        return booking_data(booking_tag, slot, **changes)

    return build


@pytest.fixture(scope="session")
def save_booking(api_as):
    """Функция: сохранить готовые данные через API и перевести бронь в нужный статус."""

    def save(user, status, data):
        booking = api_as(user).create(data)
        # Статус меняет администратор: может ли user подтвердить бронь, требования не говорят.
        if status == "confirmed":
            return api_as(ADMIN).confirm(booking["id"])
        if status == "cancelled":
            return api_as(ADMIN).cancel(booking["id"])
        return booking

    return save


@pytest.fixture
def create_booking(save_booking, new_booking):
    """Готовая бронь через API: create_booking(OTHER_USER) возвращает ответ сервера.

    Статус и данные можно задать: create_booking(USER, "confirmed", free_slot(room=46), guests=4).
    """

    def create(user, status="pending", slot=None, **changes):
        return save_booking(user, status, new_booking(slot, **changes))

    return create


@pytest.fixture
def saved_bookings(api_as, booking_tag):
    """Функция: брони этого теста, которые сейчас есть на сервере.

    saved_bookings(USER) — только те, что видит этот пользователь.
    """
    return lambda user=ADMIN: tagged_bookings(api_as(user), booking_tag)


@pytest.fixture(scope="session")
def users_db(base_url):
    """База стенда, только для уборки пользователей. Проверяется до того, как тест их создаст."""
    stand = database_name(base_url)
    assert stand == MONGO_DB, f"Стенд работает с базой {stand}, а уборка настроена на {MONGO_DB}"
    with MongoClient(MONGO_URL, serverSelectionTimeoutMS=5_000) as client:
        client.admin.command("ping")
        yield UsersDb(client[MONGO_DB])


@pytest.fixture
def new_user(users_db):
    """Функция: данные нового пользователя, new_user(name="Ab"). Регистрирует его сам тест.

    После теста, даже упавшего, удаляются все пользователи с этими e-mail и их брони.
    В тесте указывайте раньше страницы: тогда уборка пойдёт после её закрытия.
    """
    emails = []

    def build(**changes):
        user = user_data(**changes)
        if user["email"]:  # с пустым e-mail удалять некого
            emails.append(user["email"])
        return user

    yield build

    errors = []
    for email in emails:
        try:
            users_db.delete_test_user(email)
        except Exception as error:  # остальных всё равно нужно удалить
            errors.append(f"{email}: {error}")
    if errors:
        pytest.fail("Уборка: не удалены пользователи:\n" + "\n".join(errors))
