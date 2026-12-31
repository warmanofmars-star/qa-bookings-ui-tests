"""Проверяет, что английская и русская версии документа не разошлись.

    python scripts/check_translations.py            # проверить все пары
    python scripts/check_translations.py --update   # записать новые отпечатки

Сравнивает структуру и содержимое, которое не переводится: заголовки, таблицы,
фрагменты в `обратных кавычках`, блоки кода, адреса ссылок, числа. Смысл текста
скрипт не понимает, поэтому в английской версии хранятся отпечатки обеих версий:
правка любой из них — ошибка, пока человек не сверит перевод и не запустит --update.

Только стандартная библиотека: скрипт исполняет служебный Python хука pre-commit.
Коды: 0 — согласовано, 1 — расхождение, 2 — ошибка запуска или формата.
"""

import argparse
import hashlib
import re
import sys
from collections import Counter
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Пары (английская версия, русская версия), пути от корня проекта, обе версии в одной папке.
# Новая пара — новая строка здесь, затем --update. Чтобы и локальный хук срабатывал
# на её файлы, добавьте их в files хука check-translations (CI проверяет все пары и так).
PAIRS = [
    ("README.md", "README.ru.md"),
]

UPDATE_COMMAND = "python scripts/check_translations.py --update"

# Чем начинается комментарий в блоке кода. Блоки на других языках сравниваются целиком.
COMMENT_MARKERS = {
    **dict.fromkeys(("sh", "bash", "shell", "powershell", "python", "yaml", "toml"), "#"),
    "mermaid": "%%",
}

FINGERPRINTS = re.compile(
    r"^<!-- translations: (\S+)=([0-9a-f]{12}) (\S+)=([0-9a-f]{12}) -->\n?", re.MULTILINE
)
# Блок кода или HTML-комментарий: внутри них нет ни заголовков, ни таблиц.
BLOCK = re.compile(
    r"^[ ]*(?P<fence>`{3,}|~{3,})(?P<info>[^\n]*)\n(?P<body>.*?)^[ ]*(?P=fence)[`~]*[ ]*$"
    r"|<!--.*?-->",
    re.MULTILINE | re.DOTALL,
)
OPEN_FENCE = re.compile(r"^[ ]*(?:`{3,}|~{3,})", re.MULTILINE)
HEADING = re.compile(r" {0,3}(#{1,6})(?:\s+(.*))?$")
TABLE_DIVIDER = re.compile(r"\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)((?:(?!\n\n).)+?)(?<!`)\1(?!`)", re.DOTALL)
# Адреса: [текст](адрес), [метка]: адрес, href="адрес" / src="адрес", адрес прямо в тексте.
LINK = re.compile(
    r"\]\(\s*<?([^)\s>]+)"
    r"|^ {0,3}\[[^\]\n]+\]:\s*(\S+)"
    r"|(?:href|src)=\"([^\"]+)\""
    r"|(https?://[^\s<>)\]]*[^\s<>)\].,;:!?])",
    re.MULTILINE,
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CYRILLIC = re.compile(r"[\u0400-\u04ff]")


class FormatError(Exception):
    """Файл нельзя проверить: его нет, он не читается или разметка сломана."""


class Section:
    """Часть документа от заголовка до следующего заголовка."""

    def __init__(self, title="", level=0):
        self.title = title
        self.level = level
        self.lines = [title]
        self.tables = []  # таблица — список строк, строка — список ячеек
        self.code = []  # блок кода — (язык, строки)

    @property
    def text(self):
        return "\n".join(self.lines)


# ---------- чтение и отпечатки ----------


def read_document(path):
    """Текст файла с LF вместо CRLF."""
    try:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError) as error:
        raise FormatError(
            f"{path.name}: файл не прочитан ({error}).\n"
            "  Что делать: вернуть файл (кодировка UTF-8) или исправить PAIRS в скрипте."
        ) from error


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def split_fingerprints(text, names):
    """(текст без служебного комментария, записанные отпечатки или None, если комментария нет)."""
    found = list(FINGERPRINTS.finditer(text))
    if not found and "<!-- translations:" not in text:
        return text, None
    if len(found) != 1 or text.count("<!-- translations:") != 1 or found[0].group(1, 3) != names:
        raise FormatError(
            f"{names[0]}: служебный комментарий с отпечатками повреждён или повторяется.\n"
            f"  Что делать: удалить все строки «<!-- translations: … -->», затем {UPDATE_COMMAND}"
        )
    return FINGERPRINTS.sub("", text), found[0].group(2, 4)


def with_fingerprints(source_text, names, target_print):
    """Английский текст с новым комментарием: на прежнем месте, а если его не было — в конце."""
    if not FINGERPRINTS.search(source_text):
        # Заготовка: пустая строка перед комментарием тоже входит в отпечаток.
        blank = "0" * 12
        source_text = source_text.rstrip("\n") + (
            f"\n\n<!-- translations: {names[0]}={blank} {names[1]}={blank} -->\n"
        )
    source_print = fingerprint(FINGERPRINTS.sub("", source_text))
    comment = f"<!-- translations: {names[0]}={source_print} {names[1]}={target_print} -->\n"
    return FINGERPRINTS.sub(lambda _: comment, source_text)


# ---------- разбор Markdown ----------


def split_comment(line, marker):
    """(код, комментарий или None). Маркер внутри кавычек и в середине слова — не комментарий."""
    quote = None
    for index, char in enumerate(line):
        if quote:
            quote = None if char == quote else quote
        elif char in "'\"":
            quote = char
        elif line.startswith(marker, index) and (index == 0 or line[index - 1].isspace()):
            return line[:index].rstrip(), line[index + len(marker) :].strip()
    return line.rstrip(), None


def parse_code(match):
    """((язык, строки без текста комментариев), тексты комментариев)."""
    language = match["info"].strip()
    marker = COMMENT_MARKERS.get(language.lower())
    lines, comments = [], []
    for line in match["body"].splitlines():
        code, comment = split_comment(line, marker) if marker else (line.rstrip(), None)
        if comment is not None:
            comments.append(comment)
            code = f"{code} {marker}" if code else marker
        lines.append(code)
    return (language, lines), comments


def split_row(line):
    line = line.strip().removeprefix("|")
    if line.endswith("|") and not line.endswith("\\|"):
        line = line[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", line)]


def parse(text, name):
    """Разбить документ на разделы."""
    blocks = []

    def hide(match):
        if match["fence"] is None:
            return ""  # HTML-комментарий читатель не видит
        blocks.append(parse_code(match))
        return f"\0{len(blocks) - 1}"

    text = BLOCK.sub(hide, text)
    if OPEN_FENCE.search(text):
        raise FormatError(
            f"{name}: блок кода открыт, но не закрыт.\n"
            "  Что делать: добавить закрывающую строку ```."
        )

    sections = [Section()]
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        line = lines[index]
        section = sections[-1]
        following = lines[index + 1] if index + 1 < len(lines) else ""
        if line.startswith("\0"):
            code, comments = blocks[int(line[1:])]
            section.code.append(code)
            # Числа и команды в комментариях сравниваются как в обычном тексте.
            section.lines += ["", *comments, ""]
        elif heading := HEADING.match(line):
            sections.append(Section(heading[2] or "", len(heading[1])))
        elif "|" in line and "|" in following and TABLE_DIVIDER.match(following):
            table = [split_row(line), split_row(following)]
            index += 2
            while index < len(lines) and "|" in lines[index]:
                table.append(split_row(lines[index]))
                index += 1
            section.tables.append(table)
            continue
        else:
            section.lines.append(line)
        index += 1
    return sections


def merge(sections):
    """Весь документ одним разделом: когда заголовки разошлись, разделы не сопоставить."""
    whole = Section()
    for section in sections:
        whole.lines += section.lines
        whole.tables += section.tables
        whole.code += section.code
    return whole


# ---------- сравнение ----------


def normal_number(number):
    """10,000 → 10000 (разделитель тысяч), 0,5 → 0.5 (десятичная запятая)."""
    if re.fullmatch(r"[1-9]\d{0,2}(?:,\d{3})+", number):
        return number.replace(",", "")
    return number.replace(",", ".")


def content(text):
    """Непереводимое содержимое текста: вид → Counter значений. Порядок слов в языках разный."""
    spans = Counter(" ".join(match[2].split()) for match in CODE_SPAN.finditer(text))
    text = CODE_SPAN.sub(" ", text)
    links = Counter()

    def take_link(match):
        address, hash_sign, _ = next(filter(None, match.groups())).partition("#")
        links[address or hash_sign] += 1
        return "] " if match[1] else " "

    text = LINK.sub(take_link, text)
    # Неразрывный пробел между цифрами — русский разделитель тысяч.
    text = re.sub(r"(?<=\d)[\u00a0\u202f](?=\d{3}(?!\d))", ",", text)
    numbers = Counter(normal_number(number) for number in NUMBER.findall(text))
    return {"фрагменты в обратных кавычках": spans, "адреса ссылок": links, "числа": numbers}


def compare_content(first, second, names, place):
    left, right = content(first), content(second)
    for kind in left:
        only_left = sorted((left[kind] - right[kind]).elements())
        only_right = sorted((right[kind] - left[kind]).elements())
        if only_left or only_right:
            details = "; ".join(
                f"только в {name}: {', '.join(values)}"
                for name, values in zip(names, (only_left, only_right), strict=True)
                if values
            )
            yield f"{place}: разные {kind} — {details}"


def compare_tables(first, second, names, place):
    if len(first) != len(second):
        yield f"{place}: разное число таблиц — {len(first)} и {len(second)}"
        return
    for number, (left, right) in enumerate(zip(first, second, strict=True), 1):
        table = f"{place}, таблица {number}"
        # Вторая строка Markdown-таблицы — разделитель |---|, в счёт строк она не входит.
        if len(left) != len(right):
            yield f"{table}: разное число строк — {len(left) - 1} и {len(right) - 1}"
            continue
        for row, (cells, other) in enumerate(zip(left, right, strict=True)):
            if row == 1:
                row_place = f"{table}, строка-разделитель"
            else:
                row_place = f"{table}, строка {max(row, 1)}"
            if len(cells) != len(other):
                yield f"{row_place}: разное число столбцов — {len(cells)} и {len(other)}"
                continue
            for column, (cell, other_cell) in enumerate(zip(cells, other, strict=True), 1):
                yield from compare_content(
                    cell, other_cell, names, f"{row_place}, столбец {column}"
                )


def compare_code(first, second, place):
    if len(first) != len(second):
        yield f"{place}: разное число блоков кода — {len(first)} и {len(second)}"
        return
    for number, ((language, lines), (other_language, other_lines)) in enumerate(
        zip(first, second, strict=True), 1
    ):
        block = f"{place}, блок кода {number}"
        if language != other_language:
            yield f"{block}: разный язык — «{language}» и «{other_language}»"
        for row, (line, other) in enumerate(zip_longest(lines, other_lines), 1):
            if line != other:
                shown = ["нет строки" if x is None else f"«{x}»" for x in (line, other)]
                yield f"{block}, строка {row}: {shown[0]} и {shown[1]}"
                break  # дальше строки могут быть просто сдвинуты


def compare_headings(first, second):
    if len(first) != len(second):
        yield f"разное число заголовков — {len(first) - 1} и {len(second) - 1}"
        return
    for number, (left, right) in enumerate(zip(first, second, strict=True)):
        if left.level != right.level:
            yield (
                f"заголовок {number}: разный уровень — "
                f"{left.level} («{left.title}») и {right.level} («{right.title}»)"
            )


def compare(source, target, names):
    """Все расхождения двух текстов, кроме отпечатков."""
    switchers = (
        f"English | [Русский]({Path(names[1]).name})",
        f"[English]({Path(names[0]).name}) | Русский",
    )
    problems, documents = [], []
    for name, text, switcher in zip(names, (source, target), switchers, strict=True):
        lines = text.split("\n")
        if lines.count(switcher) != 1:
            problems.append(f"{name}: под заголовком нужна ровно одна строка «{switcher}»")
        # Строка остаётся пустой: номера остальных строк не сдвигаются.
        documents.append("\n".join("" if line == switcher else line for line in lines))

    for number, line in enumerate(documents[0].split("\n"), 1):
        if CYRILLIC.search(line):
            problems.append(f"{names[0]}, строка {number}: кириллица в английской версии: {line}")

    both = f"{names[0]} и {names[1]}"
    first, second = (parse(text, name) for text, name in zip(documents, names, strict=True))
    headings = list(compare_headings(first, second))
    problems += [f"{both}: {problem}" for problem in headings]
    if headings:
        first, second = [merge(first)], [merge(second)]
    for left, right in zip(first, second, strict=True):
        title = f"раздел «{right.title}»" if right.title else "начало файла"
        place = f"{both}, {'весь файл' if headings else title}"
        problems += compare_content(left.text, right.text, names, place)
        problems += compare_tables(left.tables, right.tables, names, place)
        problems += compare_code(left.code, right.code, place)
    return problems


# ---------- запуск ----------


def check_pair(root, names, update):
    """Проверить пару, при update записать отпечатки. True — согласовано."""
    path = root / names[0]
    source_text = read_document(path)
    target = read_document(root / names[1])
    source, recorded = split_fingerprints(source_text, names)
    pair = f"{names[0]} и {names[1]}"

    problems = compare(source, target, names)
    for problem in problems:
        print(f"{problem}\n  Что делать: привести обе версии к одному виду, затем {UPDATE_COMMAND}")

    current = (fingerprint(source), fingerprint(target))
    changed = [
        name
        for name, old, new in zip(names, recorded or ("", ""), current, strict=True)
        if old != new
    ]

    if update:
        if problems:
            print(f"{pair}: отпечатки НЕ записаны, сначала исправьте расхождения выше")
            return False
        if not changed:
            print(f"{pair}: отпечатки уже актуальны")
            return True
        new_text = with_fingerprints(source_text, names, current[1])
        path.write_text(new_text, encoding="utf-8", newline="\n")
        print(f"{pair}: отпечатки записаны (изменены: {', '.join(changed)})")
        return True

    if recorded is None:
        raise FormatError(
            f"{names[0]}: нет служебного комментария с отпечатками.\n"
            f"  Что делать: сверить обе версии, затем {UPDATE_COMMAND}"
        )
    for name in changed:
        other = names[1] if name == names[0] else names[0]
        print(
            f"{name}: файл изменён, а отпечаток в {names[0]} старый.\n"
            f"  Что делать: внести ту же правку в {other}, затем {UPDATE_COMMAND}"
        )
    if problems or changed:
        return False
    print(f"{pair}: согласованы")
    return True


def main(argv=None, root=ROOT, pairs=None):
    parser = argparse.ArgumentParser(description="Проверка, что версии документа не разошлись")
    parser.add_argument(
        "--update", action="store_true", help="записать новые отпечатки, если расхождений нет"
    )
    update = parser.parse_args(argv).update
    code = 0
    for names in pairs or PAIRS:
        try:
            if not check_pair(root, names, update):
                code = max(code, 1)
        except FormatError as error:
            print(error)
            code = 2
    return code


if __name__ == "__main__":
    # Символ, которого нет в кодировке консоли Windows, не должен ронять проверку.
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.exit(main())
