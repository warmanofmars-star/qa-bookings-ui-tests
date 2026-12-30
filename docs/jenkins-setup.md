# Jenkins

`Jenkinsfile` описывает стадии и статусы, вся логика — в `ci/run.sh`: тот же прогон можно
[запустить локально](development.md#ci-прогон-локально). У каждой сборки свой чистый стенд. Стенды 8091 и 8092
она не трогает.

Jenkins общий с [API-проектом](https://github.com/warmanofmars-star/qa-bookings-api-tests/blob/main/docs/jenkins-setup.md).
Плагины, инструмент Allure, credentials и туннель ngrok уже настроены, подробности — там. Здесь только то, что нужно этой job.

## Что уже должно быть

| Что | Где проверить |
|---|---|
| образы `qa-bookings-advanced:3.0.0` и `qa-bookings-advanced:3.1.0-rc` в Docker хоста, ghcr.io не нужен | `docker images qa-bookings-advanced` |
| плагины Pipeline, Git, GitHub, JUnit, Credentials Binding, Allure | Manage Jenkins → Plugins |
| один инструмент Allure, версия 2 | Manage Jenkins → Tools |
| credentials `TG_BOT_TOKEN` и `TG_CHAT_ID`, вид Secret text | Manage Jenkins → Credentials → Global |
| Jenkins URL: из него берутся ссылки в Telegram и в отчёте | Manage Jenkins → System |

Первой сборке нужен интернет: базовый образ, библиотеки и Chromium. Дальше они берутся из кэша Docker.

## Создать job

1. New Item → имя `qa-bookings-ui-tests` → **Pipeline** → OK.
2. Triggers: **GitHub hook trigger for GITScm polling**.
3. Pipeline → Definition: **Pipeline script from SCM** → Git:
   - Repository URL: `https://github.com/warmanofmars-star/qa-bookings-ui-tests.git`;
   - Credentials: можно не указывать, репозиторий публичный. Токен API-проекта выдан только на его репозиторий;
   - Branch Specifier: `*/main`;
   - Script Path: `Jenkinsfile`.
4. Save → **Build Now**. Первая сборка вручную обязательна: после неё начинают действовать настройки из `Jenkinsfile` и вебхук.

Сменили Branch Specifier — тоже запустите одну сборку вручную.

## Вебхук

У каждого репозитория он свой, а туннель и адрес общие с API-проектом:

1. GitHub → этот репозиторий → Settings → Webhooks → Add webhook.
2. Payload URL: `https://<домен>.ngrok-free.dev/github-webhook/`, со слешем в конце. Content type: `application/json`.
   Events: **Just the push event**.
3. Проверка: Recent Deliveries → ответ `200`, после push появляется сборка «Started by GitHub push».

Пока туннель не запущен, вебхуки не доходят. Потом их можно отправить снова: Recent Deliveries → Redeliver.

## Стадии и статусы

| Стадия | Что делает | Если не прошла |
|---|---|---|
| Prepare | проверяет Docker, `compose.ci.yaml` и образы стенда | FAILURE, тестов не будет |
| Build | собирает образ `qa-bookings-ui-tests-ci:jenkins` | FAILURE, тестов не будет |
| Selftests | проверяет сами инструменты, без сети и стенда | FAILURE, следующие стадии идут |
| Stable 3.0.0 | все тесты на 3.0.0 | FAILURE, следующие стадии идут |
| RC 3.1.0-rc | все тесты на 3.1.0-rc | есть упавшие — UNSTABLE, сбой инфраструктуры — FAILURE |
| Allure report | ищет секреты, затем публикует отчёт | FAILURE, отчёта нет |
| Post Actions | убирает стенд, результаты и скриншоты из workspace, затем пишет в Telegram | только предупреждение в логе |

Статус сборки — худший из стадий. Причины — в описании сборки и в логе после слова `ПРИЧИНА`. Коды команд:
[development.md](development.md#ci-прогон-локально). Известные дефекты (`xfailed`) сборку не роняют.

**Время.** Замер 30.12.2026, две сборки одновременно: 7–8 минут каждая, из них образ тестов почти с нуля — 80 с.
Таймаут — 30 минут. Сборка идёт одна, следующая ждёт в очереди.

**Процессы.** `TEST_PROCESSES = '3'`, как на GitHub. Две сборки сразу занимали в среднем 5–6 ядер из 24, в пике 12,
и около 3 ГБ памяти.

**API-проект может собираться одновременно.** Имена проектов Compose (`qaui-ci-` и `qabt-ci-`), сети, образы тестов
и их метки разные, портов хоста нет. Уборка удаляет только своё. Общие только образы приложения и `mongo:7`, их никто не меняет.

## Результаты

| Что | Где | Сколько хранится |
|---|---|---|
| тесты (JUnit) | Test Result на странице сборки, `xfailed` там считается как skipped | 30 сборок |
| отчёт | Allure Report на странице сборки | 10 сборок |
| скриншоты упавших тестов | Build Artifacts, `reports/screenshots-…` | 10 сборок |

Trace не сохраняется: в нём токен и файлы приложения. Нужен trace — повторите тест
[на локальном стенде](development.md#если-тест-упал).

Плагин Allure получает только `reports/allure-results/`: эту папку `ci/run.sh report` оставляет, если секретов нет.
Нет результатов одной из сборок — отчёт будет по другой, с пометкой «отчёт неполный» в описании сборки. На статус пометка не влияет.

## Telegram

Сообщение начинается с «QA Bookings UI, Jenkins», чтобы не путать его с API-проектом и GitHub Actions. В нём статус, причины,
числа по стадиям и ссылка на сборку.

| Результат | Сообщение |
|---|---|
| `SUCCESS` | ✅, а если отчёт неполный — ⚠️ |
| `UNSTABLE` | ⚠️ |
| `FAILURE` | ❌ |
| `ABORTED`: остановили вручную или сработал таймаут | нет |

Сбой отправки статус не меняет, причина — в конце лога. Расшифровка строк `telegram: ПРЕДУПРЕЖДЕНИЕ`:
[github-actions.md](github-actions.md#уведомления-в-telegram). В Jenkins вместо `TELEGRAM_TOKEN` и `TELEGRAM_TO` —
credentials `TG_BOT_TOKEN` и `TG_CHAT_ID`.

## Частые ошибки

| Сообщение | Причина | Что делать |
|---|---|---|
| `нет образа qa-bookings-advanced:…` | образа нет в Docker хоста | загрузить: `docker load` |
| `Docker недоступен` | нет доступа к `docker.sock` | проверить, как запущен контейнер Jenkins |
| `образ тестов не собрался` | PyPI, Debian, Docker Hub или сервер Playwright недоступны; неверный хэш в `requirements.txt` | смотреть лог стадии, повторить сборку |
| `нужно имя с префиксом qaui-ci-` | `COMPOSE_PROJECT_NAME` переопределён в job | убрать переопределение |
| `стенд … не поднялся` | приложение или MongoDB не прошли проверку готовности | логи обоих контейнеров — ниже в той же стадии |
| `собрано тестов …, а в отчёте …` | процесс pytest аварийно завершился | искать в логе `worker gw… crashed`, повторить сборку |
| `нет отчёта selftests` | selftests не запустились. Частая причина: новому selftest нужен файл, которого нет в образе | добавить файл в `.dockerignore`, раздел selftests |
| `Allure: найдены секреты` | в результат попал токен или пароль без маскировки | файл и вид секрета — в логе стадии. Исправить `tests/masking.py` или тест |
| `Allure: результатов нет` | тесты не дали результатов ни на одной сборке | смотреть стадии Stable и RC |
| `Allure: отчёт не опубликован, сбой плагина или инструмента` | нет инструмента Allure, или он не запустился | лог стадии, Manage Jenkins → Tools |
| `уборка завершилась с кодом …` | Docker не удалил контейнер или сеть | `docker ps -a`, затем `COMPOSE_PROJECT_NAME=<проект из лога> sh ci/run.sh down` |
| `Could not find credentials entry` | нет credentials с нужным ID | завести в Global, вид Secret text |
| `Couldn't find any revision to build` | нет такой ветки | Branch Specifier |
| после push нет сборки | туннель выключен, неверный Payload URL или не было первой сборки вручную | Recent Deliveries в настройках вебхука |
| нет ссылки Allure Report или скриншотов у старой сборки | они хранятся у последних 10 сборок | так задумано |
