# QA Bookings UI Tests

English | [Русский](README.ru.md)

[![lint](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml)
[![ui-tests](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml)

**[Live Allure report](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)**: results of the latest published run on `main`, both builds. No GitHub login is needed. The report is in Russian.

[![Main page of the Allure report on 31 December 2026: 630 test results. Build 3.0.0 has 282 passed and 33 known defects, build 3.1.0-rc has 254 passed and 61 known defects. There are no other failures.](docs/images/allure-report.png)](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)

Automated UI tests for QA Bookings, a hotel booking web app with 50 rooms. The tests open the app in a real browser and work with it as a user does.
QA Bookings is a training application, not a real product. I started this project on a QA automation course and then continued it on my own.
The tests are black-box: expected results come from the requirements, not from the code of the app. The requirements document, `REQUIREMENTS.md`, and the Docker images of the app are course material, so they are deliberately not published.

## Two projects, one app

The server is tested in a separate project, [qa-bookings-api-tests](https://github.com/warmanofmars-star/qa-bookings-api-tests).

| Project | What it checks |
|---|---|
| UI tests (this project) | what the user sees and can do: forms, tables, messages, a change of user, server and network failures |
| [API tests](https://github.com/warmanofmars-star/qa-bookings-api-tests) | what the server answers and saves: rules, access rights, the API contract, records in MongoDB, concurrent requests |

Each rule is checked where it is easier to see. Large sets of combinations, such as date overlaps and search parameters, are checked through the API, without a browser. The UI tests check that the screen shows the result correctly. A defect is reported in the project where its cause is.

## What is tested

| Area | Examples of checks |
|---|---|
| Login and registration | correct and wrong data, logout, page reload, expired login, double click |
| Bookings | create, edit, confirm, cancel and delete; field limits; 1–30 nights; occupied dates; form errors |
| Prices | the price in the form, in the table and on the room cards |
| Bookings table | search, filters, sorting, pages |
| Rooms | the list of 50 rooms, search for free rooms, booking from a room card |
| Access rights | what a guest, a user and an admin can see and do |
| Statistics | numbers before and after a booking is created, changed or deleted |
| Reports | order a CSV report, wait, download, check rows and columns |
| Change of user | the next user in the same tab must not see data of the previous one |
| Failures | server errors, a lost connection, HTML instead of JSON, no answer |

The full map of rules and tests is in [docs/COVERAGE.md](docs/COVERAGE.md).

## What makes this project interesting

- **Registry of known defects.** A test becomes `xfailed` only if it fails for the recorded reason. If it fails differently or starts to pass, the run is red: [tests/known_defects.yaml](tests/known_defects.yaml), [tests/known_defects.py](tests/known_defects.py).
- **Two builds, one test suite.** The same tests run on the stable build 3.0.0 and the release candidate 3.1.0-rc. In CI each build gets its own clean app and database: [compose.ci.yaml](compose.ci.yaml), [ci/run.sh](ci/run.sh).
- **Parallel run with separate data.** Each process has its own two users and its own booking dates. Three tests depend on all bookings in the app, so they run separately: [config.py](config.py), [data/builders.py](data/builders.py), [tests/parallel_run.py](tests/parallel_run.py).
- **Server and network failures.** A test breaks one request of one page, and the other requests go to the real server. If the request was not sent, the test fails: [tests/failures.py](tests/failures.py), [tests/test_failed_loading.py](tests/test_failed_loading.py), [tests/test_failed_saving.py](tests/test_failed_saving.py).
- **Late answers.** One test failed at random: a delayed request was sent during the next step. The search for the cause led to three defects: #31, #33 and #34. Now the tests hold a request and release it after the new login, so the defects show up every time: [tests/test_expired_login.py](tests/test_expired_login.py), [tests/test_user_switch.py](tests/test_user_switch.py).
- **Page Objects without checks.** Classes in `pages` only find elements and perform actions. All checks are in the tests: [pages/](pages/).
- **Secrets are masked in the public report.** Tokens and passwords are replaced before the files are written. A separate script scans the results before CI publishes them: [tests/masking.py](tests/masking.py), [ci/scan_report_secrets.py](ci/scan_report_secrets.py).
- **Tests for the test code.** `selftests` check the registry, masking, the cleanup of users, CI reports and more. They need no app and no browser: [selftests/](selftests/).

## Defects found

All 13 defects are open and exist on both builds.

| Issue | What the user sees | Build | Rule |
|---|---|---|---|
| [#6](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/6) | The table is empty after the only booking on the last page is deleted, although other bookings are left | 3.0.0, 3.1.0-rc | not described directly |
| [#8](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/8) | A slow answer to an old room search replaces the new result | 3.0.0, 3.1.0-rc | not described directly |
| [#9](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/9) | A visitor who is not logged in cannot see the rooms | 3.0.0, 3.1.0-rc | §2 (roles) |
| [#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11) | After logout, the next user in the same tab sees data of the previous one | 3.0.0, 3.1.0-rc | BR-08 (data access) |
| [#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12) | A report stays in `processing` forever after one failed status check | 3.0.0, 3.1.0-rc | §7 (reports) |
| [#15](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15) | A double click on the registration button can create two users with one e-mail | 3.0.0, 3.1.0-rc | §8 (login and registration) |
| [#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16) | When the login expires, the booking window with guest data stays open over the login form | 3.0.0, 3.1.0-rc | BR-08 (data access) |
| [#18](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18) | If the saved login cannot be checked because of a failure, the login form opens without a message | 3.0.0, 3.1.0-rc | BR-11 (errors) |
| [#19](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19) | After one `500` answer to `GET /api/info`, the new booking button does nothing until the page is reloaded | 3.0.0, 3.1.0-rc | §2 (roles) |
| [#20](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20) | If the list of rooms cannot be loaded, the new booking button does nothing and shows no error | 3.0.0, 3.1.0-rc | §2 (roles), BR-11 (errors) |
| [#31](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/31) | A late `401` for a request of the previous login logs the user out of the new one | 3.0.0, 3.1.0-rc | not described directly |
| [#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33) | A late successful answer shows data of the previous user to the next one | 3.0.0, 3.1.0-rc | BR-08 (data access) |
| [#34](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34) | A late answer to an earlier login replaces the user who has already logged in | 3.0.0, 3.1.0-rc | BR-08 (data access) |

"Not described directly" means that the requirements do not cover this case. The issue explains why the behaviour looks wrong.

Server defects that are visible on the screen are kept in the [API project](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues). The UI tests currently run into seven of them: [the list with tests](docs/COVERAGE.md#known-defects).

## Current results

The newest numbers are in the [live Allure report](https://warmanofmars-star.github.io/qa-bookings-ui-tests/). The table shows the results on 31 December 2026, from [docs/COVERAGE.md](docs/COVERAGE.md):

| Build | Tests | Passed | xfailed | Failed |
|---|---|---|---|---|
| 3.0.0 | 315 | 282 | 33 | 0 |
| 3.1.0-rc | 315 | 254 | 61 | 0 |

Here `xfailed` means "a known defect is still there". It does not mean a flaky test. One defect can affect many tests. The 28 extra `xfailed` on 3.1.0-rc come from server defects of that build, and 20 of them from one defect, [#2 of the API project](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/2).

## Tech stack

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

The pre-push hook runs all UI tests on the local 3.0.0 build. For each pull request, GitHub Actions runs code checks, selftests and the UI tests on both builds. After a merge the same checks run again on `main`. Then the Allure report is published on GitHub Pages, also when tests fail. It is not published if the results are incomplete or a secret is found. A push to `main` can also start the same tests in a local Jenkins, which keeps its own report. Both CI systems send the results to Telegram. For a pull request, a message comes only when something fails.

## Project structure

| Folder | Contents |
|---|---|
| `.github/` | GitHub Actions workflows and Dependabot settings |
| `api/` | a small API client: prepares, checks and cleans up test data |
| `ci/` | scripts shared by Jenkins and GitHub Actions |
| `data/` | test data, room table, reader of CSV reports |
| `db/` | deletes the users created by the tests |
| `docs/` | documentation |
| `env/` | Docker Compose for the local app, both builds |
| `pages/` | Page Objects |
| `scripts/` | pre-push hook and translation check |
| `selftests/` | tests for the test code |
| `tests/` | UI tests, fixtures, pytest plugins, registry of known defects |

## Running the tests

**The Docker images of the application are private, because they are course material. Without access to them you can run only the selftests.**

Selftests from scratch (Python 3.14):

```sh
git clone https://github.com/warmanofmars-star/qa-bookings-ui-tests.git
cd qa-bookings-ui-tests
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest selftests
```

All UI tests, if the image `qa-bookings-advanced:3.0.0` is loaded into Docker:

```sh
python -m playwright install chromium
docker compose -f env/compose.yaml up -d --wait
python -m pytest -n 6        # parallel tests
python -m pytest -m serial   # tests that must run alone
```

The app opens at `http://localhost:8091`. The second build, Allure and a local CI run are described in [docs/development.md](docs/development.md) (in Russian).

## Known limitations

- The tests run only in Chromium.
- An expired login is checked with a damaged token. The tests do not wait for a real token to expire.
- The creation time of a booking is checked only with the browser in UTC.
- Reports cannot be deleted through the API, so they stay in the database after a run.
- Some behaviour is not described in the requirements. Tests that rely on it are marked as assumptions in the [open questions](docs/COVERAGE.md#open-questions).

## How the project is developed

Changes are made in branches and merged through pull requests. A new defect gets a GitHub issue first, and only then an entry in the registry.
The code was written with the help of an AI agent (Claude Code). Planning, review and merging are done by me.

## Documentation

- [Coverage map, known defects and open questions](docs/COVERAGE.md)
- [Development guide](docs/development.md) (in Russian)
- [GitHub Actions: reports, notifications and app images](docs/github-actions.md) (in Russian)
- [Jenkins setup](docs/jenkins-setup.md) (in Russian)

## License

The code in this repository is licensed under the [Apache License 2.0](LICENSE).

The license does not cover the QA Bookings app, its Docker images, its requirements and its API specification. They are course material and are not published here.

<!-- translations: README.md=c720d026fc28 README.ru.md=6b64508f7e93 -->
