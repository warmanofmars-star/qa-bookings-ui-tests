"""Раздел «Отчёты»: заказ CSV и список отчётов."""

from playwright.sync_api import Download, Locator, Page

from pages.step import step


class ReportRow:
    """Строка одного отчёта."""

    def __init__(self, root: Locator, report_id: str):
        self.root = root
        self.id = report_id
        self.filter = root.get_by_role("cell").nth(1)
        self.status = root.get_by_test_id("report-status")
        self.rows_count = root.get_by_test_id("report-rows")
        self.download_button = root.get_by_role("button", name="Скачать CSV")

    @step("Скачать отчёт CSV")
    def download(self) -> Download:
        with self.root.page.expect_download() as download:
            self.download_button.click()
        return download.value


class ReportsPage:
    def __init__(self, page: Page):
        self.page = page
        self.status_filter = page.get_by_label("Статус броней в отчёте")
        self.create_button = page.get_by_role("button", name="Сформировать CSV")
        self.rows = page.get_by_test_id("report-row")

    @step("Заказать отчёт CSV")
    def create(self, status: str | None = None) -> ReportRow:
        """Заказать отчёт (без status — по всем броням) и вернуть его строку."""
        if status:
            self.status_filter.select_option(status)
        # id нового отчёта берём из ответа сервера: по нему находится нужная строка.
        with self.page.expect_response(
            lambda response: (
                response.request.method == "POST" and response.url.endswith("/api/reports")
            )
        ) as created:
            self.create_button.click()
        report_id = created.value.json()["id"]
        return ReportRow(self.rows.filter(has_text=report_id), report_id)
