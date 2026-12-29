"""Окно брони: создание и изменение. Форма одна, отличаются заголовок и кнопка отправки."""

from playwright.sync_api import Page

from pages.step import step


class BookingForm:
    def __init__(self, page: Page, title="Новое бронирование", submit="Создать"):
        self.page = page
        self.window = page.get_by_role("dialog", name=title)
        self.heading = self.window.get_by_role("heading")
        # По test id, а не по роли: ошибку и подсветку проверяем и в уже закрытом окне.
        form = page.get_by_test_id("booking-form")
        # Ключи — имена полей в API: так поля названы и в данных теста, и в тексте ошибки.
        self.fields = {
            "name": form.get_by_label("Имя гостя"),
            "email": form.get_by_label("Email"),
            "roomNumber": form.get_by_label("Номер"),
            "guests": form.get_by_label("Гостей"),
            "checkIn": form.get_by_label("Заезд"),
            "checkOut": form.get_by_label("Выезд"),
            "notes": form.get_by_label("Пожелания"),
        }
        self.room_options = self.fields["roomNumber"].locator("option")
        self.highlighted_fields = form.locator(".invalid")
        self.price_preview = form.get_by_test_id("booking-price-preview")
        self.price = form.get_by_test_id("booking-price-value")
        self.error = form.get_by_test_id("booking-error")
        self.submit_button = form.get_by_role("button", name=submit)
        self.cancel_button = form.get_by_role("button", name="Отмена")
        self.close_button = self.window.get_by_role("button", name="Закрыть")

    @step("Заполнить форму брони")
    def fill(self, data: dict):
        """Заполнить поля из data, остальные не трогать."""
        for name, value in data.items():
            if name == "roomNumber":
                self.fields[name].select_option(str(value))
            else:
                self.fields[name].fill(str(value))

    @step("Отправить форму брони")
    def submit(self):
        self.submit_button.click()

    @step("Создать бронь через форму")
    def create(self, data: dict):
        self.fill(data)
        self.submit()

    @step("Закрыть окно брони кнопкой «Отмена»")
    def cancel(self):
        self.cancel_button.click()

    @step("Закрыть окно брони крестиком")
    def close(self):
        self.close_button.click()

    @step("Нажать Escape")
    def press_escape(self):
        self.page.keyboard.press("Escape")
