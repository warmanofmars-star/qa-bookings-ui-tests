# QA Bookings UI Tests

[![lint](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/lint.yml)
[![ui-tests](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml/badge.svg?branch=main)](https://github.com/warmanofmars-star/qa-bookings-ui-tests/actions/workflows/ui-tests.yml)
[![Allure report](https://img.shields.io/badge/Allure-live%20report-orange)](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)

**[Open the live test report](https://warmanofmars-star.github.io/qa-bookings-ui-tests/)**: both builds, steps, known defects with links to issues, screenshots. No GitHub login is needed.

UI tests for QA Bookings, a small training web app for booking rooms.
The tests open the app in a real browser and check registration, login, logout, an expired login and work with bookings:
creating, editing, confirming, cancelling and deleting them, prices, form errors and access rights,
the bookings table: search, filters, sorting and pages,
the rooms section: the list, search for free rooms and booking from a room card,
the statistics, CSV reports, a change of user in the same tab,
and what the user sees when the server or the network fails.
The same tests run on two builds of the app, 3.0.0 and 3.1.0-rc.
Tests for known defects are marked as `xfailed` by a small register. Each one is linked to an issue of [this project](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues) or, if the cause is on the server, of the [API project](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues).
The tests create their own bookings and users and delete them afterwards. Reports cannot be deleted, so they stay in the database.
A parallel run also registers its own test users once and uses them again in the next runs.

What is covered and what is missing: [docs/COVERAGE.md](docs/COVERAGE.md).

**Please note:** QA Bookings is a training app, not a real product. Its Docker image is private
and is not included in this repository. Without the image you can read the code, but you cannot
run the tests.

## Stack

- Python 3.14
- Playwright and pytest
- pytest-xdist to run the tests in parallel
- requests to prepare and clean up test data through the API
- pymongo to delete the users created by the tests: the API cannot do it
- PyYAML to read the register of known defects
- Docker Compose for the local test environment
- Allure for the test report of both builds, published on GitHub Pages
- ruff, pre-commit and pip-tools for code quality
- GitHub Actions for code checks and for all UI tests on both builds: every run starts its own clean copy of the app in Docker. Details (in Russian): [docs/github-actions.md](docs/github-actions.md)

## How to run

You need Python 3.14, Docker and the `qa-bookings-advanced:3.0.0` image loaded into Docker.

Create a virtual environment and activate it:

```
python -m venv .venv
.venv\Scripts\activate           # Windows
source .venv/bin/activate        # macOS / Linux
```

Install the packages and the browser, start the app and run the tests:

```
python -m pip install -r requirements.txt
python -m playwright install chromium
docker compose -f env/compose.yaml up -d --wait
python -m pytest
```

The app opens at http://localhost:8091.

## More information

Setup, test options and development rules (in Russian): [docs/development.md](docs/development.md).
