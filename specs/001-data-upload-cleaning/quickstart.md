# Quickstart: Data Upload and Cleaning

## Prerequisites

- Python 3.11 or newer
- A virtual environment with the backend dependencies installed
- A CSV file with `date`, `description`, and `amount` headers; `category` is
  optional
- Uploads are limited to 5 MiB (5 * 1024 * 1024 bytes)

## Run the API

From the repository root:

```powershell
python -m uvicorn backend.app.main:app --reload
```

The service is available at `http://127.0.0.1:8000`.

## Run tests

```powershell
python -m pytest backend/tests
python -m mypy --config-file backend/mypy.ini backend/app
```

The test suite must cover required-column validation, malformed dates and
amounts, missing-value defaults, category normalization, blank-row handling,
duplicate removal, and the `POST /upload` success and error contracts.

## Validate a successful upload

```powershell
curl.exe -X POST "http://127.0.0.1:8000/upload" `
  -F "file=@backend\Test_Data\test.csv"
```

Expected result:

- HTTP 200
- `status` is `success`
- `columns` contains `date`, `description`, `amount`, and `category`
- For the included sample, `summary` reports 3 input rows, 1 duplicate removed,
  and 2 output rows
- `preview` contains standardized dates and normalized values

## Validate an invalid upload

Create a temporary CSV with a non-numeric amount, then upload it:

```powershell
$invalidCsv = Join-Path $env:TEMP "invalid-transactions.csv"
"date,description,amount`n2026-01-02,Coffee,not-a-number" |
  Set-Content -Encoding utf8 $invalidCsv
curl.exe -X POST "http://127.0.0.1:8000/upload" `
  -F "file=@$invalidCsv"
Remove-Item $invalidCsv
```

Expected result:

- HTTP 400
- `status` is `error`
- `errors` identifies the affected column and row when applicable
- No partial dataset is returned as a successful result

The cleaned dataset is not persisted after the request.
