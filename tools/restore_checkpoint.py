"""Восстановить контрольную точку, не потеряв свой код.

    python tools/restore_checkpoint.py путь/к/CP-1B.zip

Если ваш файл отличается от файла из архива, он сначала копируется
в новую папку _backup/<дата_время>_<код>/. Файлы, которых нет в архиве, не удаляются.
"""

import shutil
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def new_backup_folder():
    """Новая папка для копий: имя не повторится даже в ту же секунду."""
    root = PROJECT / "_backup"
    root.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_")
    return Path(tempfile.mkdtemp(prefix=stamp, dir=root))


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print("Укажите путь к архиву: python tools/restore_checkpoint.py CP-1B.zip")
        return 1
    backup = None  # папка копий создаётся, только если есть что сохранять
    saved, names = [], set()
    with zipfile.ZipFile(sys.argv[1]) as archive:
        for name in archive.namelist():
            if name.endswith("/"):
                continue
            target = (PROJECT / name).resolve()
            if not target.is_relative_to(PROJECT):
                print(f"Пропущен подозрительный путь: {name}")
                continue
            names.add(name)
            content = archive.read(name)
            if target.exists():
                # разница только в переводах строк не считается изменением
                old = target.read_bytes().replace(b"\r\n", b"\n")
                if old == content.replace(b"\r\n", b"\n"):
                    continue
                if backup is None:
                    backup = new_backup_folder()
                copy = backup / name
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, copy)
                saved.append(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

    print(f"Восстановлено: {Path(sys.argv[1]).name}")
    if saved:
        print(f"Ваши прежние версии сохранены в {backup.relative_to(PROJECT)}:")
        for name in saved:
            print("  ", name)
    extra = [
        path.relative_to(PROJECT).as_posix()
        for path in (PROJECT / "tests").rglob("test_*.py")
        if path.relative_to(PROJECT).as_posix() not in names
    ]
    if extra:
        print("Эти тесты не из архива, они остались и тоже будут запускаться:")
        for name in extra:
            print("  ", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
