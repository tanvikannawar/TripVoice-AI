# TripVoice AI — Backend API Testing

[![Backend API Tests](https://github.com/tanvikannawar/TripVoice-AI/actions/workflows/backend-tests.yml/badge.svg)](https://github.com/tanvikannawar/TripVoice-AI/actions/workflows/backend-tests.yml)

TripVoice AI is a FastAPI travel planner that generates day-by-day itineraries and estimates trip costs. This project demonstrates API validation, regression testing, and automated testing in CI.

## Test coverage

| Area | What the tests verify |
|---|---|
| Health check | `GET /health` reports that the API is healthy |
| Request validation | Missing destinations, whitespace-only destinations, and zero-day trips return `422` |
| Valid trip | A one-day trip returns one itinerary day and the correct daily budget |
| Fallback behavior | The planner uses available attractions when no recommendations match and returns a general itinerary when all three Overpass servers time out |

The seven pytest tests run in GitHub Actions, which uploads a JUnit XML report. A separate local Postman collection run passed four assertions across the valid-trip and blank-destination requests.

## Run the tests

From the project root with Python 3.13:

```powershell
python -m pip install -r requirements.txt
python -m pytest tests -v --junitxml=reports/tripvoice-tests.xml
```

## Regression example

A destination containing only spaces originally returned HTTP `200`. I reproduced the issue with pytest, added validation that trims whitespace and rejects blank destinations, and verified the fix in pytest, Postman, and GitHub Actions.