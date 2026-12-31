# QA Bookings UI Tests

[English](README.md) | Русский

[![lint](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml)
[![ui-tests](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml)

**[Живой отчёт Allure](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)**: результаты последнего опубликованного прогона на `main`, обе сборки. Вход в GitHub не нужен. Отчёт на русском языке.

[![Главная страница отчёта Allure на 31 декабря 2026 года: 630 результатов тестов. На сборке 3.0.0 прошли 282 теста и 33 упали из-за известных дефектов, на сборке 3.1.0-rc — 254 и 61. Других падений нет.](docs/images/allure-report.png)](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)

Автотесты интерфейса QA Bookings — веб-приложения для бронирования отеля на 50 номеров. Тесты открывают приложение в настоящем браузере и работают с ним как пользователь.
QA Bookings — учебное приложение, а не настоящий продукт. Я начал этот проект на курсе по автоматизации тестирования, а потом продолжил его самостоятельно.
Тесты написаны по принципу чёрного ящика: ожидаемые результаты взяты из требований, а не из кода приложения. Документ с требованиями, `REQUIREMENTS.md`, и Docker-образы приложения — материалы курса, поэтому они намеренно не публикуются.

## Два проекта, одно приложение

Сервер проверяется в отдельном проекте, [qa-bookings-api-tests](https://github.com/warmanofmars-star/qa-bookings-api-tests).

| Проект | Что проверяет |
|---|---|
| UI-тесты (этот проект) | что пользователь видит и может сделать: формы, таблицы, сообщения, смена пользователя, сбои сервера и сети |
| [API-тесты](https://github.com/warmanofmars-star/qa-bookings-api-tests) | что сервер отвечает и сохраняет: правила, права доступа, контракт API, записи в MongoDB, одновременные запросы |

Каждое правило проверяется там, где его легче увидеть. Большие наборы сочетаний, например пересечения дат и параметры поиска, проверяются через API, без браузера. UI-тесты проверяют, что экран правильно показывает результат. Дефект заводится в том проекте, где его причина.

## Что проверяется

| Область | Примеры проверок |
|---|---|
| Вход и регистрация | верные и неверные данные, выход, перезагрузка страницы, истёкший вход, двойной клик |
| Бронирования | создание, изменение, подтверждение, отмена и удаление; границы полей; 1–30 ночей; занятые даты; ошибки в форме |
| Цены | цена в форме, в таблице и на карточках номеров |
| Таблица бронирований | поиск, фильтры, сортировка, страницы |
| Номера | список из 50 номеров, поиск свободных, бронирование с карточки номера |
| Права доступа | что видят и могут делать гость, пользователь и админ |
| Статистика | числа до и после создания, изменения и удаления бронирования |
| Отчёты | заказать отчёт CSV, дождаться, скачать, проверить строки и столбцы |
| Смена пользователя | следующий пользователь в той же вкладке не должен видеть данные предыдущего |
| Сбои | ошибки сервера, обрыв сети, HTML вместо JSON, нет ответа |

Полная карта правил и тестов — в [docs/COVERAGE.md](docs/COVERAGE.md).

## Чем интересен проект

- **Реестр известных дефектов.** Тест получает `xfailed`, только если падает по записанной причине. Если он падает иначе или начал проходить, прогон красный: [tests/known_defects.yaml](tests/known_defects.yaml), [tests/known_defects.py](tests/known_defects.py).
- **Две сборки, один набор тестов.** Одни и те же тесты запускаются на стабильной сборке 3.0.0 и на релиз-кандидате 3.1.0-rc. В CI у каждой сборки свои чистые приложение и база: [compose.ci.yaml](compose.ci.yaml), [ci/run.sh](ci/run.sh).
- **Параллельный запуск со своими данными.** У каждого процесса свои два пользователя и свои даты бронирований. Три теста зависят от всех бронирований в приложении, поэтому идут отдельно: [config.py](config.py), [data/builders.py](data/builders.py), [tests/parallel_run.py](tests/parallel_run.py).
- **Сбои сервера и сети.** Тест ломает один запрос одной страницы, остальные идут на настоящий сервер. Если запрос не был отправлен, тест падает: [tests/failures.py](tests/failures.py), [tests/test_failed_loading.py](tests/test_failed_loading.py), [tests/test_failed_saving.py](tests/test_failed_saving.py).
- **Поздние ответы.** Один тест случайно падал: отложенный запрос уходил во время следующего шага. Поиск причины привёл к трём дефектам: #31, #33 и #34. Теперь тесты задерживают запрос и отпускают его после нового входа, поэтому дефекты видны каждый раз: [tests/test_expired_login.py](tests/test_expired_login.py), [tests/test_user_switch.py](tests/test_user_switch.py).
- **Page Object без проверок.** Классы в `pages` только находят элементы и выполняют действия. Все проверки — в тестах: [pages/](pages/).
- **Секреты в публичном отчёте замаскированы.** Токены и пароли заменяются до записи файлов. Отдельный скрипт проверяет результаты, прежде чем CI их опубликует: [tests/masking.py](tests/masking.py), [ci/scan_report_secrets.py](ci/scan_report_secrets.py).
- **Тесты для кода тестов.** `selftests` проверяют реестр, маскировку, уборку пользователей, отчёты CI и не только. Приложение и браузер им не нужны: [selftests/](selftests/).

## Найденные дефекты

Все 13 дефектов открыты и есть на обеих сборках.

| Issue | Что видит пользователь | Сборка | Правило |
|---|---|---|---|
| [#6](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/6) | После удаления единственного бронирования на последней странице таблица пустая, хотя другие бронирования остались | 3.0.0, 3.1.0-rc | прямо не описано |
| [#8](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/8) | Медленный ответ на старый поиск номеров заменяет новый результат | 3.0.0, 3.1.0-rc | прямо не описано |
| [#9](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/9) | Посетитель без входа не может посмотреть номера | 3.0.0, 3.1.0-rc | §2 (роли) |
| [#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11) | После выхода следующий пользователь в той же вкладке видит данные предыдущего | 3.0.0, 3.1.0-rc | BR-08 (доступ к данным) |
| [#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12) | После одной неудачной проверки статуса отчёт навсегда остаётся в `processing` | 3.0.0, 3.1.0-rc | §7 (отчёты) |
| [#15](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15) | Двойной клик по кнопке регистрации может создать двух пользователей с одним e-mail | 3.0.0, 3.1.0-rc | §8 (вход и регистрация) |
| [#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16) | Когда вход истёк, окно бронирования с данными гостя остаётся поверх формы входа | 3.0.0, 3.1.0-rc | BR-08 (доступ к данным) |
| [#18](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18) | Если сохранённый вход не удалось проверить из-за сбоя, форма входа открывается без сообщения | 3.0.0, 3.1.0-rc | BR-11 (ошибки) |
| [#19](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19) | После одного ответа `500` на `GET /api/info` кнопка нового бронирования не работает до перезагрузки страницы | 3.0.0, 3.1.0-rc | §2 (роли) |
| [#20](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20) | Если список номеров не загрузился, кнопка нового бронирования ничего не делает и не показывает ошибку | 3.0.0, 3.1.0-rc | §2 (роли), BR-11 (ошибки) |
| [#31](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/31) | Поздний `401` на запрос прошлого входа закрывает новый вход | 3.0.0, 3.1.0-rc | прямо не описано |
| [#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33) | Поздний успешный ответ показывает следующему пользователю данные предыдущего | 3.0.0, 3.1.0-rc | BR-08 (доступ к данным) |
| [#34](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34) | Поздний ответ на более ранний вход подменяет пользователя, который уже вошёл | 3.0.0, 3.1.0-rc | BR-08 (доступ к данным) |

«Прямо не описано» значит, что требования не говорят об этом случае. Почему поведение похоже на ошибку, объяснено в issue.

Дефекты сервера, которые видны на экране, живут в [API-проекте](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues). Сейчас UI-тесты встречают семь таких дефектов: [список с тестами](docs/COVERAGE.md#known-defects).

## Текущие результаты

Самые свежие числа — в [живом отчёте Allure](https://warmanofmars-star.github.io/qa-bookings-ui-tests/). В таблице — результаты на 31 декабря 2026 года, из [docs/COVERAGE.md](docs/COVERAGE.md):

| Сборка | Тесты | Прошли | xfailed | Упали |
|---|---|---|---|---|
| 3.0.0 | 315 | 282 | 33 | 0 |
| 3.1.0-rc | 315 | 254 | 61 | 0 |

Здесь `xfailed` означает «известный дефект всё ещё на месте», а не нестабильный тест. Один дефект может затронуть много тестов. Ещё 28 `xfailed` на 3.1.0-rc дают дефекты сервера этой сборки, и 20 из них — один дефект, [#2 API-проекта](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/2).

## Технологии

Python 3.14, Playwright, pytest, pytest-xdist, requests, PyMongo, PyYAML, Allure, Docker Compose, GitHub Actions, Jenkins, ruff, pre-commit, pip-tools, Dependabot.

## CI

```mermaid
flowchart LR
    A[pre-push hook] --> B[GitHub Actions]
    B --> C[merge to main]
    C --> D[GitHub Actions on main]
    D --> E[Allure report on GitHub Pages]
    C --> F[local Jenkins]
    F --> G[Allure report in Jenkins]
    D --> H[Telegram]
    F --> H
```

Хук pre-push запускает все UI-тесты на локальной сборке 3.0.0. GitHub Actions для каждого pull request запускает проверки кода, selftests и UI-тесты на обеих сборках. После слияния те же проверки идут ещё раз на `main`. Затем отчёт Allure публикуется на GitHub Pages, в том числе при упавших тестах. Он не публикуется, если результаты неполные или найден секрет. Push в `main` может запустить те же тесты и в локальном Jenkins, который хранит свой отчёт у себя. Обе системы CI отправляют результаты в Telegram. Для pull request сообщение приходит, только если что-то упало.

## Структура проекта

| Папка | Содержимое |
|---|---|
| `.github/` | workflows GitHub Actions и настройки Dependabot |
| `api/` | маленький клиент API: готовит, проверяет и убирает тестовые данные |
| `ci/` | скрипты, общие для Jenkins и GitHub Actions |
| `data/` | тестовые данные, таблица номеров, чтение отчётов CSV |
| `db/` | удаление пользователей, которых создали тесты |
| `docs/` | документация |
| `env/` | Docker Compose для локального приложения, обе сборки |
| `pages/` | Page Object |
| `scripts/` | хук pre-push и проверка перевода |
| `selftests/` | тесты для кода тестов |
| `tests/` | UI-тесты, фикстуры, плагины pytest, реестр известных дефектов |

## Запуск тестов

**Docker-образы приложения приватные: это учебный материал курса. Без доступа к ним можно запустить только selftests.**

Selftests с нуля (Python 3.14):

```sh
git clone https://github.com/warmanofmars-star/qa-bookings-ui-tests.git
cd qa-bookings-ui-tests
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest selftests
```

Все UI-тесты, если образ `qa-bookings-advanced:3.0.0` загружен в Docker:

```sh
python -m playwright install chromium
docker compose -f env/compose.yaml up -d --wait
python -m pytest -n 6        # параллельные тесты
python -m pytest -m serial   # тесты, которые должны идти отдельно
```

Приложение открывается на `http://localhost:8091`. Вторая сборка, Allure и локальный прогон CI описаны в [docs/development.md](docs/development.md).

## Известные ограничения

- Тесты идут только в Chromium.
- Истёкший вход проверяется с испорченным токеном. Тесты не ждут, пока истечёт настоящий токен.
- Время создания бронирования проверяется только в браузере с поясом UTC.
- Отчёты нельзя удалить через API, поэтому после прогона они остаются в базе.
- Часть поведения в требованиях не описана. Тесты, которые на него опираются, отмечены как допущения в [открытых вопросах](docs/COVERAGE.md#open-questions).

## Как ведётся разработка

Изменения делаются в ветках и вливаются через pull request. Для нового дефекта сначала заводится issue на GitHub и только потом — запись в реестре.
Код написан с помощью ИИ-агента (Claude Code). Планирование, ревью и слияние — за мной.

## Документация

- [Карта покрытия, известные дефекты и открытые вопросы](docs/COVERAGE.md)
- [Руководство по разработке](docs/development.md)
- [GitHub Actions: отчёты, уведомления и образы приложения](docs/github-actions.md)
- [Настройка Jenkins](docs/jenkins-setup.md)

## Лицензия

Код в этом репозитории распространяется под лицензией [Apache License 2.0](LICENSE).

Лицензия не распространяется на приложение QA Bookings, его Docker-образы, требования и спецификацию API. Это материалы курса, здесь они не публикуются.
