from time import perf_counter

import pytest

from backend.app.cleaning import CANONICAL_COLUMNS, CleaningError, clean_csv


def test_clean_csv_canonicalizes_headers_and_returns_four_fields():
    csv = (
        b"\xef\xbb\xbf DATE , Description , AMOUNT , CATEGORY , ignored\n"
        b"2026-01-02, Coffee ,-4.50, food ,unused\n"
    )

    result = clean_csv(csv)

    assert result.columns == list(CANONICAL_COLUMNS)
    assert result.summary.input_rows == 1
    assert result.summary.output_rows == 1
    assert [transaction.model_dump() for transaction in result.preview] == [
        {
            "date": "2026-01-02",
            "description": "Coffee",
            "amount": -4.5,
            "category": "Food",
        }
    ]


@pytest.mark.parametrize(
    ("csv", "code", "field"),
    [
        (b"description,amount\nCoffee,1\n", "missing_columns", "date"),
        (b"date,description,amount\nnot-a-date,Coffee,1\n", "invalid_rows", "date"),
        (b"date,description,amount\n2026-01-01,Coffee,nope\n", "invalid_rows", "amount"),
    ],
)
def test_clean_csv_reports_actionable_validation_errors(csv, code, field):
    with pytest.raises(CleaningError) as raised:
        clean_csv(csv)

    error = raised.value
    assert error.code == code
    assert error.errors[0].field == field
    if code == "invalid_rows":
        assert error.errors[0].row == 2


@pytest.mark.parametrize("csv", [b"", b"date,description,amount\n"])
def test_clean_csv_rejects_empty_or_header_only_files(csv):
    with pytest.raises(CleaningError) as raised:
        clean_csv(csv)

    assert raised.value.code in {"empty_file", "no_transactions"}


def test_clean_csv_normalizes_mixed_dates_and_missing_text():
    csv = (
        b"date,description,amount,category\n"
        b"2026-01-02,  Coffee  ,-4.50,  fOoD  \n"
        b"January 3 2026,,1000,\n"
    )

    result = clean_csv(csv)

    assert [transaction.model_dump() for transaction in result.preview] == [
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


def test_clean_csv_removes_blank_rows_and_normalized_duplicates():
    csv = (
        b"date,description,amount,category\n"
        b"2026-01-02, Coffee ,-4.50, food \n"
        b",,,\n"
        b"2026-01-02,Coffee,-4.50,FOOD\n"
    )

    result = clean_csv(csv)

    assert result.summary.input_rows == 3
    assert result.summary.blank_rows_removed == 1
    assert result.summary.duplicates_removed == 1
    assert result.summary.output_rows == 1
    assert result.summary.preview_rows == 1


def test_clean_csv_rejects_ambiguous_dates():
    csv = b"date,description,amount\n02/03/2026,Coffee,-4.50\n"

    with pytest.raises(CleaningError) as raised:
        clean_csv(csv)

    assert raised.value.code == "invalid_rows"
    assert raised.value.errors[0].code == "invalid_date"
    assert raised.value.errors[0].field == "date"
    assert raised.value.errors[0].row == 2


def test_clean_csv_rejects_file_blank_after_cleaning():
    csv = b"date,description,amount,category\n,,, \n,,,\n"

    with pytest.raises(CleaningError) as raised:
        clean_csv(csv)

    assert raised.value.code == "no_transactions"


def test_clean_csv_rejects_malformed_utf8():
    csv = b"date,description,amount\n2026-01-01,Coffee,\xff\n"

    with pytest.raises(CleaningError) as raised:
        clean_csv(csv)

    assert raised.value.code == "unreadable_csv"


def test_clean_csv_processes_10000_rows_under_five_seconds():
    rows = "\n".join(
        f"2026-01-01,Transaction {index},-{index}.50,Category"
        for index in range(10_000)
    )
    csv = f"date,description,amount,category\n{rows}\n".encode()

    started = perf_counter()
    result = clean_csv(csv)
    elapsed = perf_counter() - started

    assert result.summary.input_rows == 10_000
    assert result.summary.output_rows == 10_000
    assert elapsed < 5
    print(f"10,000-row cleaning completed in {elapsed:.3f}s")
