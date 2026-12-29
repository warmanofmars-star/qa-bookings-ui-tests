"""Ищет секреты в результатах Allure. Без этой проверки результаты никуда не загружаются.

    python ci/scan_report_secrets.py [папка]      # по умолчанию allure-results

Секреты: JWT, Authorization, токены и пароли, сохранённый вход. Лишними считаются и файлы,
которых в результатах быть не должно, например trace. Само значение никогда не печатается.
Коды: 0 — чисто, 1 — найдено, 2 — папки нет или она пуста.
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from masking import MASK, find_secrets, is_secret_name, known_in  # noqa: E402

TEXT_FILES = {".json", ".txt", ".properties"}
PNG = b"\x89PNG\r\n\x1a\n"
FULL_JWT = re.compile(r"eyJ[\w-]{5,}\.eyJ[\w-]{5,}\.")


def json_strings(value):
    """Все строки JSON уже без экранирования, поля — вместе с именем."""
    if isinstance(value, dict):
        # Параметр шага и поле сохранённого входа: {"name": "password", "value": "…"}.
        shown = value.get("value")
        if is_secret_name(value.get("name")) and shown and shown != MASK:
            yield f'"password": "{shown}"'
        for key, item in value.items():
            if isinstance(item, str):
                yield f"{json.dumps(key)}: {json.dumps(item, ensure_ascii=False)}"
            yield from json_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from json_strings(item)
    elif isinstance(value, str):
        yield value


def scan_png(data):
    """Картинка — не текст: общие шаблоны находили бы в ней случайные совпадения."""
    text = data.decode("latin-1")
    kinds = ["JWT"] if FULL_JWT.search(text) else []
    return kinds + (["known password"] if known_in(text) else [])


def scan_file(path):
    """Виды секретов в файле."""
    data = path.read_bytes()
    if path.suffix == ".png" and data.startswith(PNG):
        return scan_png(data)
    if path.suffix not in TEXT_FILES:
        return ["unexpected file"]
    text = data.decode("utf-8", errors="replace")
    kinds = set(find_secrets(text))
    if path.suffix == ".json":
        try:
            for string in json_strings(json.loads(text)):
                kinds.update(find_secrets(string))
        except ValueError:
            kinds.add("broken JSON")
    return sorted(kinds)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Поиск секретов в результатах Allure")
    parser.add_argument("directory", nargs="?", default="allure-results", type=Path)
    directory = parser.parse_args(argv).directory
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    if not files:
        print(f"{directory}: no such directory or it is empty", file=sys.stderr)
        return 2
    found = 0
    for path in files:
        for kind in scan_file(path):
            found += 1
            print(f"{path.relative_to(directory)}: {kind}")
    # По этой строке ci/run.sh видит, что проверены все файлы.
    print(f"{len(files)} file(s) scanned, {found} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
