"""Защита уборки пользователей (db/users_db.py): база поддельная, стенд не нужен."""

import pytest

from data.builders import user_data
from db.users_db import TEST_DOMAIN, UnsafeDelete, UsersDb, is_test_email

EMAIL = f"reg-0123456789@{TEST_DOMAIN}"


class FakeCollection:
    """Коллекция в памяти: условие — только точное равенство полей."""

    def __init__(self, documents, log):
        self.documents = documents
        self.log = log

    def find(self, query):
        return [doc for doc in self.documents if query.items() <= doc.items()]

    def delete_one(self, query):
        assert set(query) == {"_id", "email"}, f"Опасное условие {query}"
        self._delete(self.find(query)[:1], "user")

    def delete_many(self, query):
        assert list(query) == ["ownerId"] and query["ownerId"], f"Опасное условие {query}"
        self._delete(self.find(query), "booking")

    def _delete(self, found, kind):
        for document in found:
            self.documents.remove(document)
            self.log.append((kind, document["_id"]))


@pytest.fixture
def log():
    """Что удалено, по порядку."""
    return []


@pytest.fixture
def database(log):
    users = [
        {"_id": 1, "email": "anna@qabookings.test"},
        {"_id": 2, "email": EMAIL},
        {"_id": 3, "email": EMAIL},  # второй с тем же e-mail: дефект двойного клика
        {"_id": 4, "email": f"reg-ffffffffff@{TEST_DOMAIN}"},
    ]
    bookings = [{"_id": 10 + owner, "ownerId": owner} for owner in (1, 2, 3, 4)]
    return {"users": FakeCollection(users, log), "bookings": FakeCollection(bookings, log)}


def test_every_user_with_email_is_deleted_after_their_bookings(database, log):
    UsersDb(database).delete_test_user(EMAIL)

    assert log == [("booking", 12), ("user", 2), ("booking", 13), ("user", 3)]


def test_unknown_test_email_deletes_nothing(database, log):
    UsersDb(database).delete_test_user(f"reg-aaaaaaaaaa@{TEST_DOMAIN}")

    assert log == []


@pytest.mark.parametrize(
    "email",
    [
        "anna@qabookings.test",
        "mark@qabookings.test",
        "admin@qabookings.test",
        "anna.gw0@qabookings.test",
        "reg-0123456789@qabookings.test",
        f"anna@{TEST_DOMAIN}",  # домен наш, но метки нет
        f"reg-0123456789@{TEST_DOMAIN}.com",
        f"reg-0123456789@x.{TEST_DOMAIN}",
        f"anna@qabookings.test,{EMAIL}",
        TEST_DOMAIN,
        "",
        None,
        {"$ne": None},
    ],
)
def test_foreign_email_is_refused(database, log, email):
    with pytest.raises(UnsafeDelete):
        UsersDb(database).delete_test_user(email)

    assert log == []


def test_built_users_are_unique_and_can_be_deleted():
    emails = [user_data()["email"] for _ in range(3)]

    assert len(set(emails)) == 3
    assert all(is_test_email(email) for email in emails)
