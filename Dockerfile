# syntax=docker/dockerfile:1
# Образ UI-тестов для CI: Python, библиотеки, Chromium и код тестов.
# Собирает и запускает его ci/run.sh (docs/development.md, «CI-прогон локально»).

# Базовый образ закреплён точно: тег + digest.
# Обновить: docker buildx imagetools inspect python:<новый тег> → новый digest.
FROM python:3.14.11-slim-trixie@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

# Браузер — в общей папке, а не в домашней: ставит его root, а запускает tester.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# Зависимости и браузер — отдельными слоями до кода: правка теста их не переустанавливает.
# Каждый пакет сверяется с хэшем из lock-файла.
COPY requirements.txt .
RUN python -m pip install --require-hashes --no-deps -r requirements.txt

# Chromium той версии, которую ждёт Playwright из requirements.txt, и его системные библиотеки.
# --no-shell: headless shell не нужен, в pytest.ini выбран полный Chromium.
# libatomic1 нужна самому установщику (Node.js внутри Playwright), в slim-образе её нет.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && python -m playwright install --with-deps --no-shell chromium \
    && rm -rf /var/lib/apt/lists/*

# Пользователь без прав root. Домашняя папка нужна Chromium, /reports — для отчётов.
RUN groupadd --gid 10001 tester \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin tester \
    && mkdir /reports \
    && chown 10001:10001 /reports

# Код — последним слоем, тесты его только читают. Что попадает в образ, решает .dockerignore.
COPY . .

USER 10001:10001

ENTRYPOINT ["python", "ci/run_tests.py"]
