"""Согласованность версий документа (scripts/check_translations.py): только временные файлы.

Настоящие README здесь не нужны: в Docker-образе, где тоже идут selftests, их нет.
"""

import pytest

from scripts.check_translations import fingerprint, main, read_document

PAIR = ("DOC.md", "DOC.ru.md")

ENGLISH = """\
# Title

English | [Русский](DOC.ru.md)

The hotel has 50 rooms and 1,200 guests, see [rules](docs/rules.md#price-rules).

## Results

Call `GET /api/rooms` and then `DELETE`. The date is 24 December 2026.

| Build | Tests |
|---|---|
| `stable` | 506 |
| [rc](https://example.com/rc) | 70 |

## Run

```sh
git clone https://example.com/repo.git
python -m pytest            # all tests
```

```mermaid
flowchart LR
    A[push] --> B[CI]
```
"""

RUSSIAN = """\
# Заголовок

[English](DOC.md) | Русский

В отеле 50 номеров и 1\u00a0200 гостей, см. [правила](docs/rules.md#правила-цены).

## Результаты

Сначала `DELETE`, перед ним `GET /api/rooms`. Дата — 24 декабря 2026 года.

| Сборка | Тесты |
|---|---|
| `stable` | 506 |
| [rc](https://example.com/rc) | 70 |

## Запуск

```sh
git clone https://example.com/repo.git
python -m pytest  # все тесты
```

```mermaid
flowchart LR
    A[push] --> B[CI]
```
"""


class Pair:
    """Две версии документа во временной папке."""

    def __init__(self, root):
        self.root = root
        self.english, self.russian = (root / name for name in PAIR)
        self.english.write_text(ENGLISH, encoding="utf-8", newline="\n")
        self.russian.write_text(RUSSIAN, encoding="utf-8", newline="\n")

    def run(self, *args):
        return main(list(args), root=self.root, pairs=[PAIR])

    @staticmethod
    def edit(path, old, new):
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, f"{old!r} must occur once in {path.name}"
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


@pytest.fixture
def pair(tmp_path, capsys):
    """Согласованная пара с записанными отпечатками."""
    result = Pair(tmp_path)
    assert result.run("--update") == 0, capsys.readouterr().out
    capsys.readouterr()
    return result


# ---------- согласованная пара ----------


def test_consistent_pair_passes(pair, capsys):
    """Перевод, порядок слов, якоря, комментарии в коде и формат чисел различаются законно."""
    assert pair.run() == 0
    assert "согласованы" in capsys.readouterr().out


def test_comment_text_with_quotes_and_hash_in_code_is_not_a_comment(pair):
    for path, comment in ((pair.english, "it's all"), (pair.russian, "это всё")):
        pair.edit(path, "git clone", f"echo 'a # b' x#y  # {comment}\ngit clone")
    assert pair.run("--update") == 0

    pair.edit(pair.russian, "'a # b'", "'a # c'")
    assert pair.run("--update") == 1


# ---------- правила: (файл, что заменить, на что, часть сообщения) ----------

VIOLATIONS = {
    "heading-missing": ("russian", "## Запуск\n", "", "разное число заголовков — 3 и 2"),
    "heading-level": ("russian", "## Запуск", "### Запуск", "заголовок 3: разный уровень"),
    "table-missing": (
        "russian",
        "| Сборка | Тесты |\n|---|---|\n| `stable` | 506 |\n"
        "| [rc](https://example.com/rc) | 70 |\n",
        "`stable` 506 [rc](https://example.com/rc) 70\n",
        "разное число таблиц — 1 и 0",
    ),
    "table-row": ("russian", "| `stable` | 506 |\n", "", "разное число строк — 3 и 2"),
    "table-column": ("russian", "| 506 |", "| 506 | |", "строка 2: разное число столбцов — 2 и 3"),
    "code-span": ("russian", "`DELETE`", "`PATCH`", "обратных кавычках"),
    "code-span-lost": ("russian", "`DELETE`", "DELETE", "обратных кавычках"),
    "code-block": ("russian", "-m pytest", "-m pytest -x", "блок кода 1, строка 2"),
    "code-block-line": ("russian", "    A[push] --> B[CI]\n", "", "нет строки"),
    "code-block-language": ("russian", "```sh", "```bash", "разный язык"),
    "code-block-missing": (
        "russian",
        "```mermaid\nflowchart LR\n    A[push] --> B[CI]\n```\n",
        "",
        "разное число блоков кода — 2 и 1",
    ),
    "link": ("russian", "docs/rules.md", "docs/other.md", "адреса ссылок"),
    "link-in-table": ("russian", "example.com/rc", "example.com/x", "адреса ссылок"),
    "number-in-text": ("russian", "50 номеров", "51 номер", "числа"),
    "number-in-table": ("russian", "| 506 |", "| 505 |", "таблица 1, строка 2, столбец 2"),
    "number-in-code-comment": ("russian", "# все тесты", "# все 9 тестов", "числа"),
    "cyrillic": ("english", "The hotel", "The отель", "строка 5: кириллица"),
    "switcher": ("russian", "[English](DOC.md) | Русский\n", "", "ровно одна строка"),
}


@pytest.mark.parametrize(
    ("version", "old", "new", "message"), VIOLATIONS.values(), ids=VIOLATIONS.keys()
)
def test_violation_is_found_and_update_refuses(pair, capsys, version, old, new, message):
    pair.edit(getattr(pair, version), old, new)
    before = pair.english.read_bytes()

    assert pair.run() == 1
    output = capsys.readouterr().out
    assert message in output
    assert "DOC.md" in output
    assert "Что делать" in output

    assert pair.run("--update") == 1
    assert "НЕ записаны" in capsys.readouterr().out
    assert pair.english.read_bytes() == before


def test_numbers_swapped_between_table_cells_are_found(pair):
    pair.edit(pair.russian, "| 506 |", "| 0 |")
    pair.edit(pair.russian, "| 70 |", "| 506 |")
    pair.edit(pair.russian, "| 0 |", "| 70 |")
    assert pair.run("--update") == 1


# ---------- отпечатки ----------


@pytest.mark.parametrize(
    ("version", "old", "new", "changed", "other"),
    [
        ("english", "The hotel has", "The big hotel has", *PAIR),
        ("russian", "В отеле", "В большом отеле", *reversed(PAIR)),
    ],
    ids=["only-english", "only-russian"],
)
def test_one_changed_version_is_found(pair, capsys, version, old, new, changed, other):
    """Правка только слов: структура та же, расхождение видно лишь по отпечатку."""
    pair.edit(getattr(pair, version), old, new)

    assert pair.run() == 1
    output = capsys.readouterr().out
    assert f"{changed}: файл изменён" in output
    assert f"{other}: файл изменён" not in output
    assert f"внести ту же правку в {other}" in output

    assert pair.run("--update") == 0
    assert pair.run() == 0


def test_update_changes_only_fingerprints_and_is_repeatable(pair):
    text = pair.english.read_text(encoding="utf-8")
    assert text.startswith(ENGLISH)
    assert text.count("<!-- translations:") == 1
    assert pair.russian.read_text(encoding="utf-8") == RUSSIAN

    assert pair.run("--update") == 0
    assert pair.english.read_text(encoding="utf-8") == text


def test_crlf_and_lf_have_the_same_fingerprint(pair):
    lf = fingerprint(read_document(pair.russian))
    for path in (pair.english, pair.russian):
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert b"\r\n" in pair.russian.read_bytes()

    assert fingerprint(read_document(pair.russian)) == lf
    assert pair.run() == 0


# ---------- ошибки запуска и формата ----------


def test_no_fingerprints_is_a_format_error(tmp_path, capsys):
    assert Pair(tmp_path).run() == 2
    assert "нет служебного комментария" in capsys.readouterr().out


@pytest.mark.parametrize("args", [[], ["--update"]], ids=["check", "update"])
@pytest.mark.parametrize("damage", ["broken-comment", "missing-file", "not-utf8", "open-fence"])
def test_format_error(pair, capsys, damage, args):
    if damage == "broken-comment":
        pair.edit(pair.english, "<!-- translations: DOC.md=", "<!-- translations: DOC.md=x")
    elif damage == "missing-file":
        pair.russian.unlink()
    elif damage == "not-utf8":
        pair.russian.write_bytes("Заголовок".encode("cp1251"))
    else:
        pair.edit(pair.russian, "B[CI]\n```\n", "B[CI]\n")

    assert pair.run(*args) == 2
    assert "Что делать" in capsys.readouterr().out


def test_unknown_argument_is_a_launch_error(pair):
    with pytest.raises(SystemExit) as error:
        pair.run("--unknown")
    assert error.value.code == 2


def test_every_pair_is_checked(tmp_path):
    """Ошибка в одной паре не скрывает расхождение в другой."""
    good, bad = tmp_path / "good", tmp_path / "bad"
    for folder in (good, bad):
        folder.mkdir()
        assert Pair(folder).run("--update") == 0
    pairs = [tuple(f"{folder}/{name}" for name in PAIR) for folder in ("bad", "good")]
    # Имена в отпечатках — пути от корня, поэтому записываем их заново.
    for folder in (good, bad):
        Pair(folder)
    assert main(["--update"], root=tmp_path, pairs=pairs) == 0

    Pair.edit(bad / "DOC.ru.md", "506", "505")
    assert main([], root=tmp_path, pairs=pairs) == 1
