"""Уборка пользователей, которых создал тест: в API их удалить нельзя, поэтому через MongoDB.

Удаление только по точному e-mail и только с тестовым доменом и меткой. Любой другой
пользователь (anna, mark, admin, anna.gw0…) — UnsafeDelete, в базе ничего не меняется.
"""

import re

TEST_DOMAIN = "ui-users.autotest.qa"
# Метка есть в каждом e-mail, рядом с ней могут быть другие символы, кроме @.
_TEST_EMAIL = re.compile(rf"[^@]*reg-[0-9a-f]{{10}}[^@]*@{re.escape(TEST_DOMAIN)}")


class UnsafeDelete(Exception):
    """Удаление отклонено: это не пользователь из теста."""


def is_test_email(email):
    return isinstance(email, str) and _TEST_EMAIL.fullmatch(email) is not None


class UsersDb:
    def __init__(self, database):
        self.users = database["users"]
        self.bookings = database["bookings"]

    def count(self, email):
        """Сколько пользователей с этим e-mail. Только для теста двойного клика."""
        return self.users.count_documents({"email": email})

    def delete_test_user(self, email):
        """Удалить пользователя и его брони. При дефекте с одним e-mail их может быть двое."""
        if not is_test_email(email):
            raise UnsafeDelete(f"{email!r}: удалять можно только пользователей из тестов")
        for user in list(self.users.find({"email": email})):
            # Сначала брони: если уборка прервётся, их владельца ещё можно найти по e-mail.
            self.bookings.delete_many({"ownerId": user["_id"]})
            self.users.delete_one({"_id": user["_id"], "email": email})
