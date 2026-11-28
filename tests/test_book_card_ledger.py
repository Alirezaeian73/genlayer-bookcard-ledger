import importlib.util
import json
import sys
import types
from pathlib import Path


class _Decorators:
    @staticmethod
    def write(function):
        return function

    @staticmethod
    def view(function):
        return function


class _UserError(Exception):
    pass


_fake_genlayer = types.ModuleType("genlayer")
_fake_genlayer.gl = types.SimpleNamespace(
    Contract=object,
    public=_Decorators(),
    vm=types.SimpleNamespace(UserError=_UserError),
)
_fake_genlayer.u256 = int
_fake_genlayer.TreeMap = dict

_contract_path = (
    Path(__file__).resolve().parents[1]
    / "contracts"
    / "book_card_ledger.py"
)

_previous_genlayer = sys.modules.get("genlayer")
sys.modules["genlayer"] = _fake_genlayer

try:
    _spec = importlib.util.spec_from_file_location(
        "book_card_ledger_under_test",
        _contract_path,
    )
    _contract = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_contract)
finally:
    if _previous_genlayer is None:
        sys.modules.pop("genlayer", None)
    else:
        sys.modules["genlayer"] = _previous_genlayer


ISBN_13 = "9780451524935"
BOOK_SAMPLE = {
    "ISBN:9780451524935": {
        "key": "/books/OL62592675M",
        "title": "1984",
        "authors": [{"name": "George Orwell"}],
        "publishers": [{"name": "Signet Classics"}],
        "publish_date": "1977",
    }
}


def test_clean_isbn13_normalizes_hyphens_and_spaces():
    assert _contract._clean_isbn("978-0-451-52493-5") == ISBN_13


def test_clean_isbn10_accepts_valid_checksum():
    assert _contract._clean_isbn("0-306-40615-2") == "0306406152"


def test_clean_isbn_rejects_invalid_checksum():
    for value in ("9780451524936", "0306406153"):
        try:
            _contract._clean_isbn(value)
        except _UserError:
            pass
        else:
            raise AssertionError(f"Expected invalid ISBN to be rejected: {value!r}")


def test_clean_isbn_rejects_invalid_format():
    for value in ("123", "97804515249AB", "", "ISBN 9780451524935"):
        try:
            _contract._clean_isbn(value)
        except _UserError:
            pass
        else:
            raise AssertionError(f"Expected invalid ISBN to be rejected: {value!r}")


def test_extract_book_reads_open_library_metadata():
    result = _contract._extract_book(
        json.dumps(BOOK_SAMPLE),
        ISBN_13,
    )

    assert result == {
        "status": "OK",
        "isbn": ISBN_13,
        "title": "1984",
        "authors": ["George Orwell"],
        "publishers": ["Signet Classics"],
        "publish_date": "1977",
        "openlibrary_key": "/books/OL62592675M",
    }


def test_extract_book_reports_isbn_not_found():
    result = _contract._extract_book("{}", ISBN_13)

    assert result == {
        "status": "NOT_FOUND",
        "isbn": ISBN_13,
    }


def test_extract_book_reports_missing_title_as_incomplete():
    payload = {
        "ISBN:9780451524935": {
            "authors": [{"name": "George Orwell"}],
            "publishers": [],
        }
    }

    result = _contract._extract_book(
        json.dumps(payload),
        ISBN_13,
    )

    assert result == {
        "status": "DATA_INCOMPLETE",
        "isbn": ISBN_13,
    }


def test_extract_book_accepts_optional_empty_metadata_lists():
    payload = {
        "ISBN:9780451524935": {
            "key": "/books/OL62592675M",
            "title": "1984",
            "authors": [],
            "publishers": [],
            "publish_date": None,
        }
    }

    result = _contract._extract_book(
        json.dumps(payload),
        ISBN_13,
    )

    assert result["status"] == "OK"
    assert result["authors"] == []
    assert result["publishers"] == []
    assert result["publish_date"] == ""


def test_extract_book_rejects_malformed_json():
    assert _contract._extract_book(
        "{not valid json",
        ISBN_13,
    ) is None


def test_extract_book_rejects_malformed_author_entries():
    payload = {
        "ISBN:9780451524935": {
            "title": "1984",
            "authors": ["George Orwell"],
            "publishers": [],
        }
    }

    assert _contract._extract_book(
        json.dumps(payload),
        ISBN_13,
    ) is None


def test_extract_book_rejects_oversized_response():
    assert _contract._extract_book(
        "x" * 40001,
        ISBN_13,
    ) is None
