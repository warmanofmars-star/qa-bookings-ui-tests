import pytest

from config import BASE_URL


@pytest.fixture(scope="session")
def base_url():
    """pytest-playwright берёт отсюда адрес: page.goto("/") открывает приложение."""
    return BASE_URL
