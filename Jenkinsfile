// UI-тесты на своём чистом стенде: 3.0.0 и 3.1.0-rc, JUnit, отчёт Allure, уведомление в Telegram.
// Вся логика — в ci/run.sh, здесь только стадии и статусы. Настройка job: docs/jenkins-setup.md.
//
// FAILURE: упали selftests или stable; код 2 в любой стадии; секреты или сбой отчёта.
// UNSTABLE: упали только тесты rc. Сбой тестов следующие стадии не останавливает.

// Префикс qaui-ci- требует ci/run.sh. Имя job и номер сборки делают проект уникальным.
def projectName() {
    def job = env.JOB_NAME.toLowerCase().replaceAll('[^a-z0-9]+', '-')
    return "qaui-ci-${job}-${env.BUILD_NUMBER}"
}

// Причина: в лог, в описание сборки и в уведомление.
def addReason(String reason) {
    echo "ПРИЧИНА: ${reason}"
    env.CI_REASONS = env.CI_REASONS ? "${env.CI_REASONS}; ${reason}" : reason
    currentBuild.description = env.CI_REASONS
}

def addResult(String line) {
    env.CI_RESULTS = env.CI_RESULTS ? "${env.CI_RESULTS}\n${line}" : line
}

// Стадия и сборка — FAILURE, следующие стадии выполняются.
def failStage(String reason) {
    addReason(reason)
    catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') {
        error(reason)
    }
}

// Prepare и Build: без них продолжать нечего, сбой останавливает сборку.
def runStep(String command, String what) {
    int code = sh(script: "sh ci/run.sh ${command}", returnStatus: true)
    if (code != 0) {
        addReason("${what}: сбой инфраструктуры (код ${code})")
        error("${what}: код ${code}")
    }
}

// JUnit на страницу сборки и числа для уведомления. Статус решает код ci/run.sh, а не плагин:
// сбой публикации (например, отчёт повреждён) не должен отменить следующие стадии.
def publishJunit(String report) {
    if (!fileExists(report)) {
        return 'отчёта JUnit нет'
    }
    try {
        def summary = junit(testResults: report, skipMarkingBuildUnstable: true, allowEmptyResults: true)
        // Плагин не отличает xfailed от skipped.
        return "passed ${summary.passCount}, xfailed и skipped ${summary.skipCount}, failed ${summary.failCount}"
    } catch (org.jenkinsci.plugins.workflow.steps.FlowInterruptedException e) {
        throw e  // сборку остановили
    } catch (Throwable e) {
        echo "ВНИМАНИЕ: отчёт JUnit не опубликован: ${e}"
        return 'чисел нет (см. лог)'
    }
}

// Trace здесь нет: ci/run.sh его не создаёт.
def archiveScreenshots(String folder) {
    if (!fileExists(folder)) {
        return  // упавших тестов нет
    }
    try {
        archiveArtifacts(artifacts: "${folder}/**")
    } catch (org.jenkinsci.plugins.workflow.steps.FlowInterruptedException e) {
        throw e
    } catch (Throwable e) {
        echo "ВНИМАНИЕ: скриншоты не сохранены: ${e}"
    }
}

// Стадия с тестами: код 0 — прошли, 1 — есть упавшие, остальное — сбой инфраструктуры.
def runSuite(String command, String what, boolean failuresUnstable) {
    int code = sh(script: "sh ci/run.sh ${command}", returnStatus: true)
    String numbers = publishJunit("reports/junit-${command}.xml")
    archiveScreenshots("reports/screenshots-${command}")
    if (code != 0 && code != 1) {
        // Числа неполного прогона обманули бы.
        addResult("${what}: сбой инфраструктуры, результат неизвестен")
        failStage("${what}: сбой инфраструктуры (код ${code})")
        return
    }
    addResult("${what}: ${numbers}")
    if (code == 1 && failuresUnstable) {
        addReason("${what}: есть упавшие тесты")
        unstable("${what}: есть упавшие тесты")
    } else if (code == 1) {
        failStage("${what}: есть упавшие тесты")
    }
}

// Плагин получает только папку, которую проверил ci/run.sh report. Коды — в шапке ci/run.sh.
def publishAllure() {
    int code
    // Ссылка на сборку в разделе «Окружение» отчёта.
    withEnv(["CI_RUN_URL=${env.BUILD_URL ?: ''}"]) {
        code = sh(script: 'sh ci/run.sh report', returnStatus: true)
    }
    if (code != 0) {
        String reason = [1: 'найдены секреты', 3: 'результатов нет'][code] ?:
            "проверка на секреты не выполнена (код ${code})"
        failStage("Allure: ${reason}, отчёт не опубликован")
        return
    }
    for (kind in ['stable', 'rc']) {
        if (!fileExists("reports/allure-results-${kind}")) {
            addReason("Allure: отчёт неполный, нет результатов ${kind}")
        }
    }
    try {
        // Инструмент не назван: берётся единственный из Manage Jenkins → Tools.
        allure([
            includeProperties: false,
            jdk: '',
            properties: [],
            reportBuildPolicy: 'ALWAYS',
            results: [[path: 'reports/allure-results']]
        ])
    } catch (org.jenkinsci.plugins.workflow.steps.FlowInterruptedException e) {
        throw e
    } catch (Throwable e) {
        // Throwable: без плагина шаг даёт NoSuchMethodError, а это не Exception.
        echo "Сбой публикации Allure: ${e}"
        failStage('Allure: отчёт не опубликован, сбой плагина или инструмента (см. лог)')
    }
}

// При любом результате, кроме ABORTED. Сбой отправки — только предупреждение в логе.
def notifyTelegram() {
    String result = currentBuild.currentResult
    if (result == 'ABORTED') {
        echo 'Сборка прервана: уведомление в Telegram не отправляется'
        return
    }
    try {
        String icon = result == 'FAILURE' ? '❌' : (result == 'SUCCESS' && !env.CI_REASONS ? '✅' : '⚠️')
        String text = "${icon} QA Bookings UI, Jenkins: ${result}\n${env.JOB_NAME} #${env.BUILD_NUMBER}\n"
        if (env.CI_REASONS) {
            text += "Причины: ${env.CI_REASONS}\n"
        }
        text += "\n${env.CI_RESULTS ?: 'Результатов нет: тесты не запускались'}\n"
        text += "\nСборка: ${env.BUILD_URL ?: 'адрес неизвестен, не задан Jenkins URL'}"
        withEnv(["TG_TEXT=${text}"]) {
            withCredentials([
                string(credentialsId: 'TG_BOT_TOKEN', variable: 'TG_BOT_TOKEN'),
                string(credentialsId: 'TG_CHAT_ID', variable: 'TG_CHAT_ID')
            ]) {
                // Токен скрипт берёт из окружения, в строках Groovy его нет.
                int code = sh(script: 'sh ci/notify_telegram.sh', returnStatus: true)
                if (code != 0) {
                    echo "ВНИМАНИЕ: уведомление в Telegram не отправлено, код скрипта ${code}"
                }
            }
        }
    } catch (org.jenkinsci.plugins.workflow.steps.FlowInterruptedException e) {
        throw e
    } catch (Throwable e) {
        echo "ВНИМАНИЕ: уведомление в Telegram не отправлено: ${e}"
    }
}

pipeline {
    agent any

    triggers {
        // Push в GitHub → вебхук.
        githubPush()
    }

    options {
        timeout(time: 30, unit: 'MINUTES')
        // Артефакты — отчёт Allure и скриншоты: они есть у последних 10 сборок.
        buildDiscarder(logRotator(numToKeepStr: '30', artifactNumToKeepStr: '10'))
        disableConcurrentBuilds()
    }

    environment {
        COMPOSE_PROJECT_NAME = projectName()
        STAND_IMAGE = 'qa-bookings-advanced:3.0.0'
        STAND_RC_IMAGE = 'qa-bookings-advanced:3.1.0-rc'
        // Свой тег: локальный ci/run.sh build не подменит образ посреди сборки.
        TESTS_CI_IMAGE = 'qa-bookings-ui-tests-ci:jenkins'
        // Замер на 24 ядрах: две сборки сразу занимают в среднем 5–6 ядер, в пике 12, и около 3 ГБ.
        // Больше не ставим: на том же Docker идут сборки API-проекта и рабочие стенды.
        TEST_PROCESSES = '3'
    }

    stages {
        stage('Prepare') {
            steps {
                script { runStep('prepare', 'Prepare') }
            }
        }

        stage('Build') {
            steps {
                script { runStep('build', 'Build') }
            }
        }

        stage('Selftests') {
            steps {
                script { runSuite('selftests', 'Selftests', false) }
            }
        }

        stage('Stable 3.0.0') {
            steps {
                script { runSuite('stable', 'Stable 3.0.0', false) }
            }
        }

        stage('RC 3.1.0-rc') {
            steps {
                script { runSuite('rc', 'RC 3.1.0-rc', true) }
            }
        }

        stage('Allure report') {
            steps {
                script { publishAllure() }
            }
        }
    }

    post {
        always {
            script {
                // Сбой уборки — только в лог.
                int code = sh(script: 'sh ci/run.sh down', returnStatus: true)
                if (code != 0) {
                    echo "ВНИМАНИЕ: уборка завершилась с кодом ${code}, проверьте docker ps -a"
                }
                // Нужное уже в папке сборки. Непроверенных результатов в workspace не остаётся.
                code = sh(script: 'rm -rf reports allure-report', returnStatus: true)
                if (code != 0) {
                    echo 'ВНИМАНИЕ: результаты в workspace не удалены'
                }
                // Последним: видны все причины, и уборка от отправки не зависит.
                notifyTelegram()
            }
        }
    }
}
