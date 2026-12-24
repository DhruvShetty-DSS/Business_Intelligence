from fastapi.testclient import TestClient

from backend.app.main import app


def test_upload_returns_success_filename_counts_and_bounded_preview(
    valid_csv_bytes,
):
    client = TestClient(app)

    response = client.post(
        "/upload",
        files={"file": ("transactions.csv", valid_csv_bytes, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["filename"] == "transactions.csv"
    assert body["columns"] == ["date", "description", "amount", "category"]
    assert body["summary"] == {
        "input_rows": 2,
        "blank_rows_removed": 0,
        "duplicates_removed": 0,
        "output_rows": 2,
        "preview_rows": 2,
    }
    assert len(body["preview"]) == body["summary"]["preview_rows"]


def test_upload_returns_structured_invalid_row_errors(malformed_rows_csv_bytes):
    response = TestClient(app).post(
        "/upload",
        files={"file": ("invalid.csv", malformed_rows_csv_bytes, "text/csv")},
    )

    assert response.status_code == 400
    body = response.json()
    assert body["status"] == "error"
    assert body["code"] == "invalid_rows"
    assert body["errors"][0]["field"] == "date"
    assert body["errors"][0]["row"] == 2
    assert "preview" not in body


def test_upload_rejects_missing_file_and_non_csv():
    client = TestClient(app)

    missing = client.post("/upload")
    unsupported = client.post(
        "/upload", files={"file": ("transactions.txt", b"not csv", "text/plain")}
    )

    assert missing.status_code == 400
    assert missing.json()["code"] == "unsupported_file"
    assert unsupported.status_code == 400
    assert unsupported.json()["code"] == "unsupported_file"


def test_upload_size_limit_accepts_just_under_and_rejects_just_over():
    limit = 5 * 1024 * 1024
    header = b"date,description,amount\n"
    row_overhead = len(b"2026-01-01,,1\n")

    def csv_with_size(size: int) -> bytes:
        description_bytes, longer_rows = divmod(
            size - len(header) - 40 * row_overhead, 40
        )
        rows = [
            b"2026-01-01,"
            + b"x" * (description_bytes + (index < longer_rows))
            + b",1\n"
            for index in range(40)
        ]
        content = header + b"".join(rows)
        assert len(content) == size
        return content

    client = TestClient(app)
    under_limit = client.post(
        "/upload",
        files={
            "file": (
                "under-limit.csv",
                csv_with_size(limit - 1),
                "text/csv",
            )
        },
    )
    over_limit = client.post(
        "/upload",
        files={
            "file": (
                "over-limit.csv",
                csv_with_size(limit + 1),
                "text/csv",
            )
        },
    )

    assert under_limit.status_code == 200
    assert over_limit.status_code == 413
    assert over_limit.json()["code"] == "upload_too_large"


def test_upload_returns_normalized_preview_and_cleaning_counts():
    csv = (
        b"date,description,amount,category\n"
        b"2026-01-02, Coffee ,-4.50, food \n"
        b",,,\n"
        b"January 3 2026,,1000,\n"
        b"2026-01-02,Coffee,-4.50,FOOD\n"
    )

    response = TestClient(app).post(
        "/upload",
        files={"file": ("normalized.csv", csv, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == {
        "input_rows": 4,
        "blank_rows_removed": 1,
        "duplicates_removed": 1,
        "output_rows": 2,
        "preview_rows": 2,
    }
    assert body["preview"] == [
        {
            "date": "2026-01-02",
            "description": "Coffee",
            "amount": -4.5,
            "category": "Food",
        },
        {
            "date": "2026-01-03",
            "description": "Unknown description",
            "amount": 1000.0,
            "category": "Uncategorized",
        },
    ]
