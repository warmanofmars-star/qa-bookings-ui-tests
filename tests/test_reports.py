"""Раздел «Отчёты»: заказ, ожидание, скачивание и содержимое CSV.

Удалить отчёт нельзя, он остаётся в базе стенда. Поэтому один отчёт проверяет сразу
всё, что по нему видно.
"""

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from checks import expect_clear_error
from config import ADMIN, OTHER_USER, USER
from data.builders import free_slot
from data.report_csv import HEADER, expected_csv_row, read_report
from failures import CHECK_REPORT, DOWNLOAD_REPORT, HTTP_500, ORDER_REPORT, broken
from pages.bookings_page import BookingsPage
from pages.header import Header
from pages.notification import ErrorNotification, SuccessNotification
from pages.reports_page import ReportsPage

pytestmark = pytest.mark.br("§7")

# §7 обещает готовый отчёт «через несколько секунд», обычного ожидания может не хватить.
REPORT_READY_TIMEOUT = 15_000  # мс


@pytest.fixture
def open_reports(open_bookings):
    """Функция: открыть «Отчёты» от имени USER или ADMIN."""

    def open_as(user):
        page = open_bookings(user).page
        Header(page).open_section("Отчёты")
        return ReportsPage(page)

    return open_as


def expect_ready(report, message=None):
    expect(report.status, message).to_have_text("ready", timeout=REPORT_READY_TIMEOUT)
    expect(report.download_button).to_be_visible()


def download_rows(report):
    """Скачать отчёт и вернуть строки. Их столько же, сколько показано на экране."""
    download = report.download()
    assert report.id in download.suggested_filename
    header, rows = read_report(download.path())
    assert header == HEADER
    expect(report.rows_count).to_have_text(str(len(rows)))
    return rows


def expect_table_loaded(page):
    """Таблица броней загружена: её запрос уже не уйдёт после выхода, без токена."""
    expect(BookingsPage(page).counter).to_contain_text("Показано")


def ids(rows):
    return [row["id"] for row in rows]


@pytest.mark.br("BR-05", "BR-08", "BR-09")
def test_user_downloads_report(
    open_reports, new_booking, save_booking, create_booking, api_as, booking_tag
):
    bookings = [
        (new_booking(name=f"Levi, Anna {booking_tag}", guests=2), "pending"),
        (new_booking(free_slot(3, room=38), name=f'Anna "Ann" {booking_tag}'), "confirmed"),
        (new_booking(free_slot(5, room=49), name=f"Анна Ковалёва {booking_tag}"), "cancelled"),
    ]
    expected = [
        expected_csv_row(save_booking(USER, status, data)["id"], data, status)
        for data, status in bookings
    ]
    foreign = create_booking(OTHER_USER)
    deleted = create_booking(USER)
    api_as(ADMIN).delete(deleted["id"])
    reports = open_reports(USER)

    report = reports.create()

    expect(report.status).to_have_text("processing")
    expect(report.download_button).to_have_count(0)
    expect_ready(report)
    rows = download_rows(report)
    for row in expected:
        assert [found for found in rows if found["id"] == row["id"]] == [row]
    assert foreign["id"] not in ids(rows)
    assert deleted["id"] not in ids(rows)


@pytest.mark.parametrize("status", ["pending", "confirmed", "cancelled"])
def test_report_with_status_filter(open_reports, create_booking, status):
    bookings = [create_booking(USER, each) for each in ("pending", "confirmed", "cancelled")]
    [expected] = [booking for booking in bookings if booking["status"] == status]
    reports = open_reports(USER)

    report = reports.create(status)

    expect(report.filter).to_have_text(status)
    expect_ready(report)
    rows = download_rows(report)
    assert {row["status"] for row in rows} == {status}
    assert ids(rows).count(expected["id"]) == 1


@pytest.mark.br("BR-08", "§2")
def test_admin_report_is_prepared_while_other_section_is_open(open_reports, create_booking):
    bookings = [create_booking(USER), create_booking(OTHER_USER)]
    reports = open_reports(ADMIN)
    header = Header(reports.page)

    report = reports.create()
    expect(report.status).to_have_text("processing")
    header.open_section("Бронирования")
    expect(report.root).to_be_hidden()
    header.open_section("Отчёты")

    expect_ready(report)
    rows = download_rows(report)
    for booking in bookings:
        assert ids(rows).count(booking["id"]) == 1


def test_failed_report_cannot_be_downloaded(open_reports):
    reports = open_reports(USER)

    def answer_failed(route):
        response = route.fetch()
        body = {**response.json(), "status": "failed", "rows": 0}
        # По openapi.yaml эти поля есть только у готового отчёта.
        body.pop("readyAt", None)
        body.pop("downloadUrl", None)
        route.fulfill(response=response, json=body)

    # Только GET /api/reports/{id}: сам заказ отчёта настоящий.
    reports.page.route("**/api/reports/*", answer_failed)

    report = reports.create()

    expect(report.status).to_have_text("failed")
    expect(report.download_button).to_have_count(0)


@pytest.mark.br("BR-08", "§8")
def test_next_user_does_not_see_reports_of_previous_one(login_page):
    header = Header(login_page.page)
    reports = ReportsPage(login_page.page)
    login_page.login(USER["email"], USER["password"])
    header.open_section("Отчёты")
    report = reports.create()
    # Отчёт готов, и приложение больше не спрашивает о нём: выход этому не мешает.
    expect_ready(report)
    expect_table_loaded(login_page.page)

    header.logout()
    login_page.login(OTHER_USER["email"], OTHER_USER["password"])
    expect(header.user_name).to_have_text(OTHER_USER["name"])
    header.open_section("Отчёты")

    expect(reports.create_button).to_be_visible()
    expect(report.root, "Виден отчёт предыдущего пользователя").to_be_hidden()


@pytest.mark.br("§8")
def test_report_becomes_ready_after_new_login(login_page):
    page = login_page.page
    header = Header(page)
    report_url = "**/api/reports/*"
    server_statuses = []

    def answer_processing(route):
        """До выхода приложение не должно узнать, что отчёт уже готов."""
        response = route.fetch()
        body = response.json()
        if response.ok:
            server_statuses.append(body["status"])
            body = {**body, "status": "processing", "rows": 0}
            body.pop("readyAt", None)
            body.pop("downloadUrl", None)
        route.fulfill(response=response, json=body)

    page.route(report_url, answer_processing)
    login_page.login(USER["email"], USER["password"])
    header.open_section("Отчёты")
    with page.expect_event(
        "response", lambda _: "ready" in server_statuses, timeout=REPORT_READY_TIMEOUT
    ):
        report = ReportsPage(page).create()
    expect(report.status).to_have_text("processing")
    expect_table_loaded(page)

    try:
        with page.expect_response(
            lambda response: report.id in response.url and response.status == 401, timeout=5_000
        ):
            header.logout()
    except PlaywrightTimeoutError:
        pass  # приложение не спрашивает о статусе без входа — это тоже правильно
    page.unroute(report_url)
    login_page.login(USER["email"], USER["password"])
    expect(header.user_name).to_have_text(USER["name"])
    header.open_section("Отчёты")

    expect_ready(report)


# --- Сбой сервера ---


@pytest.mark.br("BR-11")
def test_report_can_be_ordered_after_error(open_reports):
    reports = open_reports(USER)
    page = reports.page

    with broken(page, ORDER_REPORT, HTTP_500):
        reports.create_button.click()
        expect_clear_error(ErrorNotification(page).root)
    expect(SuccessNotification(page).root).to_have_count(0)
    expect(reports.rows).to_have_count(0)

    report = reports.create()

    expect_ready(report)
    expect(reports.rows).to_have_count(1)


@pytest.mark.br("BR-11")
def test_report_can_be_downloaded_after_error(open_reports, create_booking):
    booking = create_booking(USER)
    reports = open_reports(USER)
    page = reports.page
    report = reports.create()
    expect_ready(report)
    files = []
    page.on("download", files.append)

    with broken(page, DOWNLOAD_REPORT, HTTP_500):
        report.download_button.click()
        expect_clear_error(ErrorNotification(page).root)
    assert files == [], "Вместо отчёта скачан ответ с ошибкой"

    assert ids(download_rows(report)).count(booking["id"]) == 1


@pytest.mark.br("BR-11")
def test_report_becomes_ready_after_failed_check(open_reports):
    reports = open_reports(USER)

    with broken(reports.page, CHECK_REPORT, HTTP_500, times=1):
        report = reports.create()
        expect(ErrorNotification(reports.page).root).to_be_visible()

    # Отчёт, заказанный позже, готов — значит, сервер снова отвечает и времени хватило.
    # Свой текст: задержка этого отчёта — не дефект ui#12.
    expect_ready(reports.create(), "Контрольный отчёт не готов")
    expect_ready(report)
