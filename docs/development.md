# Работа с проектом

UI-тесты QA Bookings на Python: Playwright + pytest. Все команды выполняются из корня проекта
с включённым окружением `.venv`.

## Установка (один раз)

Нужны Python 3.14, Docker и образ приложения `qa-bookings-advanced:3.0.0`. Образ приватный:
из интернета он не скачивается, его загружают в Docker из файла командой `docker load`.

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
pre-commit install
```

На macOS и Linux окружение включается так: `source .venv/bin/activate`.

`requirements-dev.txt` включает и библиотеки тестов, и инструменты разработки.
Только для запуска тестов достаточно `requirements.txt`.

## Структура проекта

| Путь | Что в нём |
|---|---|
| `config.py` | адрес приложения и учебные пользователи |
| `pages/` | Page Object: локаторы и действия страниц. Проверок (`expect`) здесь нет, они только в тестах |
| `tests/conftest.py` | фикстуры: страница входа и готовый вход |
| `tests/` | тесты |
| `tests/demos/`, `practice/` | учебные примеры, в обычный прогон не входят |
| `env/` | Docker Compose для стенда |
| `scripts/`, `tools/` | служебные скрипты |

## Стенд

Перед работой:

```
docker compose -f env/compose.yaml up -d --wait
```

Приложение: http://localhost:8091

После работы:

```
docker compose -f env/compose.yaml stop
```

## Запуск тестов

| Команда | Что делает |
|---|---|
| `python -m pytest` | все тесты, без окна браузера |
| `python -m pytest --headed --slowmo 500` | с окном, замедленно |
| `python -m pytest tests/test_login.py` | один файл |

Другой адрес приложения задаёт переменная окружения `BASE_URL`.

Файлы в `tests/demos/` в обычный прогон не входят: часть этих тестов падает специально.
Их запускают по одному, команда есть в начале каждого файла.

### Какую фикстуру взять

| Фикстура | Что даёт | Когда брать |
|---|---|---|
| `page` | пустая страница браузера | нужно самому управлять открытием приложения |
| `login_page` | `LoginPage`, форма входа уже открыта | тест проверяет сам вход или выход |
| `user_page` | страница приложения, вошёл обычный пользователь | вход — только подготовка к проверке |
| `admin_page` | то же, вошёл администратор | нужны права администратора |

`user_page` и `admin_page` — обычные `Page`, их передают в Page Object: `BookingsPage(user_page)`.
Страница у каждого теста новая, а вход выполняется один раз за прогон для каждой нужной роли.
Токен хранится только в памяти и действует один час.

Выход из системы проверяйте через `login_page`: у готового входа один токен на все тесты.

### Если тест упал

Trace и скриншот упавшего теста лежат в `test-results/<имя теста>/`. Открыть trace:

```
python -m playwright show-trace test-results/<имя теста>/trace.zip
```

В нём видны шаги теста, состояние страницы на каждом шаге и сетевые запросы.
Следующий запуск pytest очищает `test-results`: нужный trace скопируйте заранее.
В trace попадают пароль и токен, поэтому не публикуйте его.

### Windows: окно браузера заблокировано

Если запуск с `--headed` падает с `exitCode=3236495362`, окно блокирует Smart App Control.
Откройте тесты в Edge (движок тот же, Chromium):

```
python -m pytest --headed --browser-channel msedge
```

## Восстановить контрольную точку

```
python tools/restore_checkpoint.py путь/к/CP-1B.zip
```

Ваши изменённые файлы перед заменой копируются в папку `_backup`.

## Разработка

Инструменты качества кода: **ruff** (проверка и форматирование, настройки в `pyproject.toml`),
**pre-commit** (проверки перед commit и push), **pip-tools** (lock-файлы зависимостей).

### Что проверяется

| Когда | Что |
|---|---|
| `git commit` | ruff (с автоисправлением), ruff format, лишние пробелы, перевод строки в конце файла, окончания строк LF, синтаксис YAML, маркеры конфликтов слияния, большие файлы |
| `git push` | UI-стенд отвечает на `/ready`, затем все тесты: `python -m pytest -q`. `BASE_URL` из терминала не учитывается |
| GitHub, `lint.yml` (pull request и push в `main`) | те же проверки, что при commit, и `pytest --collect-only`: тесты импортируются и собираются. Сами UI-тесты там не запускаются: нет стенда и браузера |

Если хук что-то исправил, коммит останавливается: проверьте изменения, сделайте `git add`
и повторите коммит.

Запустить проверки вручную:

```
pre-commit run --all-files
python scripts/pre_push_tests.py
```

Если стенд выключен или тесты упали, push останавливается с подсказкой. Осознанно запушить
без тестов (например, правку только документации): `git push --no-verify`.

### Зависимости

| Файл | Что в нём |
|---|---|
| `requirements.in` | прямые зависимости тестов, только нижние границы версий |
| `requirements-dev.in` | инструменты разработчика; общие пакеты — тех же версий, что в `requirements.txt` |
| `requirements.txt`, `requirements-dev.txt` | lock-файлы: точные версии всех пакетов и хэши. Руками не правим |

Добавить зависимость: дописать её в `.in` и пересобрать оба lock-файла, сначала основной, потом dev:

```
pip-compile --allow-unsafe --generate-hashes --strip-extras requirements.in
pip-compile --allow-unsafe --generate-hashes --strip-extras requirements-dev.in
python -m pip install -r requirements-dev.txt
```

Обновить один пакет: добавить к команде `--upgrade-package <имя>`. Обновить всё: `--upgrade`.

- После обновления `ruff` поставьте ту же версию в `.pre-commit-config.yaml` (`rev` у `ruff-pre-commit`).
- После обновления `playwright` снова выполните `python -m playwright install chromium`.
