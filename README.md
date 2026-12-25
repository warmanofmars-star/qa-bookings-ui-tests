# QA Bookings UI Tests

UI tests for QA Bookings, a small training web app for booking rooms.
The tests open the app in a real browser and check successful login, rejected login, logout
and what a signed-in user or admin sees.

**Please note:** QA Bookings is a training app, not a real product. Its Docker image is private
and is not included in this repository. Without the image you can read the code, but you cannot
run the tests.

## Stack

- Python 3.14
- Playwright and pytest
- Docker Compose for the local test environment
- ruff, pre-commit and pip-tools for code quality
- GitHub Actions for code checks (UI tests run locally)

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
