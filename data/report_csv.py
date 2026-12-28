"""CSV отчёта (§7): разбор файла и ожидаемая строка брони."""

import csv

from data.builders import nights_between
from data.rooms import expected_price

# Заголовок из openapi.yaml, GET /api/reports/{id}/download.
HEADER = "id,name,email,roomNumber,checkIn,checkOut,guests,status,nights,totalPrice".split(",")


def read_report(path):
    """Заголовок и строки файла: каждая строка — словарь «столбец → текст»."""
    # utf-8-sig читает файл и с BOM, и без него: о BOM требования молчат.
    with open(path, encoding="utf-8-sig", newline="") as file:
        header, *lines = csv.reader(file)
    return header, [dict(zip(header, line, strict=True)) for line in lines]


def expected_csv_row(booking_id, data, status):
    """Строка, которая должна получиться из отправленных данных. Цена — по требованиям."""
    nights = nights_between(data["checkIn"], data["checkOut"])
    row = {
        **data,
        "id": booking_id,
        "status": status,
        "nights": nights,
        "totalPrice": expected_price(data["roomNumber"], nights),
    }
    return {column: str(row[column]) for column in HEADER}
