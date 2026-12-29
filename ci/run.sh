#!/bin/sh
# Запуск UI-тестов в CI на своём чистом стенде (GitHub Actions, потом Jenkins).
# Только POSIX sh и Docker: Python есть лишь в образе тестов.
#
#   COMPOSE_PROJECT_NAME=qaui-ci-local sh ci/run.sh <команда> [аргументы pytest]
#
#   prepare  версии Docker, проверка compose.ci.yaml, наличие образов стенда
#   build    сборка образа тестов (до 3 попыток)
#   stable   тесты на 3.0.0     → reports/junit-stable.xml, reports/screenshots-stable/
#   rc       тесты на 3.1.0-rc  → reports/junit-rc.xml, reports/screenshots-rc/
#   down     убрать контейнеры, сеть и тома проекта, старые версии образа тестов
#
# Коды выхода stable и rc:
#   0 — все тесты прошли; 1 — есть упавшие;
#   2 — сбой инфраструктуры (нет образа, стенд не поднялся, нет отчёта, тестов 0, иной код pytest).
#
# Окружение:
#   COMPOSE_PROJECT_NAME         обязательно, с префиксом qaui-ci-
#   STAND_IMAGE, STAND_RC_IMAGE  образы приложения
#   TESTS_CI_IMAGE               имя образа тестов
#   TEST_PROCESSES               число процессов pytest, от 1 до 6
#   CI_CPUSET                    ядра для всех контейнеров, например 0-3

set -u

PREFIX=qaui-ci-
IMAGE_LABEL=ru.qa-bookings.ci-image=qa-bookings-ui-tests
REPORTS=reports

: "${TESTS_CI_IMAGE:=qa-bookings-ui-tests-ci:latest}"
: "${STAND_IMAGE:=qa-bookings-advanced:3.0.0}"
: "${STAND_RC_IMAGE:=qa-bookings-advanced:3.1.0-rc}"
export TESTS_CI_IMAGE STAND_IMAGE STAND_RC_IMAGE
# Git Bash в Windows иначе превратит /reports в путь Windows.
export MSYS_NO_PATHCONV=1

log() { printf 'ci: %s\n' "$*"; }
infra() { printf 'ci: СБОЙ ИНФРАСТРУКТУРЫ: %s\n' "$*" >&2; }

# Имя проекта проверяется до любой команды docker: down не должен удалить чужое.
check_project() {
    P=${COMPOSE_PROJECT_NAME:-}
    case $P in
        "$PREFIX"?*) ;;
        *)
            infra "COMPOSE_PROJECT_NAME='$P': нужно имя с префиксом $PREFIX"
            exit 2
            ;;
    esac
    case $P in
        *[!a-z0-9_-]*)
            infra "COMPOSE_PROJECT_NAME='$P': допустимы только a-z 0-9 _ -"
            exit 2
            ;;
    esac
}

# Файл и проект заданы явно: COMPOSE_FILE из окружения не действует.
dc() { docker compose -p "$P" -f compose.ci.yaml "$@"; }

need_image() {
    if ! docker image inspect "$1" >/dev/null 2>&1; then
        infra "нет образа $1 ($2)"
        return 1
    fi
}

# Код выхода остановленного контейнера; пусто — не создан или не стартовал.
# Код docker compose run не годится: 1 он возвращает и при своих ошибках.
exit_code() {
    started=$(docker inspect -f '{{.State.StartedAt}}' "$1" 2>/dev/null) || return 0
    case $started in 0001-*) return 0 ;; esac
    docker inspect -f '{{.State.ExitCode}}' "$1"
}

cmd_prepare() {
    log "проект: $P"
    docker version --format 'ci: Docker client {{.Client.Version}}, server {{.Server.Version}}' || {
        infra "Docker недоступен"
        exit 2
    }
    docker compose version
    dc config --quiet || {
        infra "ошибка в compose.ci.yaml"
        exit 2
    }
    ok=0
    need_image "$STAND_IMAGE" "стенд 3.0.0, STAND_IMAGE" || ok=2
    need_image "$STAND_RC_IMAGE" "стенд 3.1.0-rc, STAND_RC_IMAGE" || ok=2
    [ "$ok" -eq 0 ] && log "образы стенда на месте: $STAND_IMAGE, $STAND_RC_IMAGE"
    exit "$ok"
}

cmd_build() {
    for attempt in 1 2 3; do
        log "сборка $TESTS_CI_IMAGE, попытка $attempt из 3"
        dc build tests-stable && exit 0
        [ "$attempt" -lt 3 ] && sleep $((attempt * 10))
    done
    infra "образ тестов не собрался за 3 попытки"
    exit 2
}

# Убрать контейнеры одной сборки: каждый прогон начинается с пустой базы.
remove_suite() {
    docker rm -f "$ctr" >/dev/null 2>&1
    dc rm --force --stop --volumes "tests-$kind" "api-$kind" "mongo-$kind" >/dev/null 2>&1
}

show_logs() {
    log "последние строки логов api-$kind и mongo-$kind:"
    dc logs --no-color --tail 30 "api-$kind"
    dc logs --no-color --tail 10 "mongo-$kind"
}

# Прогон на одной сборке: $1 — stable или rc, $2 — образ приложения.
run_suite() {
    kind=$1 image=$2
    shift 2
    ctr=$P-tests-$kind-run
    report=$REPORTS/junit-$kind.xml
    screenshots=$REPORTS/screenshots-$kind
    # Старые результаты не должны сойти за новые.
    rm -rf "$report" "$screenshots"
    mkdir -p "$REPORTS"
    ok=0
    need_image "$TESTS_CI_IMAGE" "образ тестов: сначала build" || ok=2
    need_image "$image" "стенд $kind" || ok=2
    [ "$ok" -eq 0 ] || exit 2

    remove_suite
    log "стенд $kind ($image), проект $P"
    if ! dc up --detach --wait "api-$kind"; then
        infra "стенд $kind не поднялся"
        show_logs
        remove_suite
        exit 2
    fi

    # Без --rm: результаты забираем из остановленного контейнера.
    dc run -T --no-deps --name "$ctr" "tests-$kind" "$@"
    code=$(exit_code "$ctr")
    if [ -n "$code" ]; then
        docker cp "$ctr:/reports/junit.xml" "$report" >/dev/null 2>&1
        docker cp "$ctr:/reports/screenshots" "$screenshots" >/dev/null 2>&1
    fi

    # Код 1 даёт и авария самого Python, поэтому без отчёта он не считается.
    result=2
    if [ -z "$code" ]; then
        infra "контейнер тестов не запускался"
    elif [ ! -s "$report" ]; then
        infra "нет отчёта (код контейнера $code)"
    elif [ "$code" -eq 0 ]; then
        log "все тесты прошли, отчёт: $report"
        result=0
    elif [ "$code" -eq 1 ]; then
        log "есть упавшие тесты, отчёт: $report"
        result=1
    else
        infra "результат неполный, причина выше (код контейнера $code)"
    fi
    [ "$result" -eq 2 ] && show_logs
    remove_suite
    exit "$result"
}

# Удаляем только своё, по имени проекта и метке своего образа. Никаких prune.
cmd_down() {
    log "уборка проекта $P"
    dc down --volumes --remove-orphans --timeout 10
    result=$?
    # Старые версии образа тестов: после новой сборки они остались без имени.
    for i in $(docker images -q --filter dangling=true --filter "label=$IMAGE_LABEL"); do
        docker rmi "$i" >/dev/null && log "удалён старый образ тестов $i"
    done
    exit "$result"
}

command=${1:-}
[ $# -gt 0 ] && shift
case $command in
    prepare | build | stable | rc | down) ;;
    *)
        echo "usage: sh ci/run.sh prepare|build|stable|rc|down [аргументы pytest]" >&2
        exit 2
        ;;
esac
check_project
cd "$(dirname "$0")/.." || exit 2
case $command in
    prepare) cmd_prepare ;;
    build) cmd_build ;;
    stable) run_suite stable "$STAND_IMAGE" "$@" ;;
    rc) run_suite rc "$STAND_RC_IMAGE" "$@" ;;
    down) cmd_down ;;
esac
