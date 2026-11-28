# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import re


MAX_RESPONSE_LENGTH = 40000


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _clean_isbn(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("ISBN must be text")

    raw_isbn = value.strip().upper()
    if re.fullmatch(r"[0-9X -]+", raw_isbn) is None:
        raise gl.vm.UserError("ISBN may contain digits, spaces, and hyphens only")

    isbn = raw_isbn.replace("-", "").replace(" ", "")

    if len(isbn) == 13 and isbn.isdigit():
        checksum_total = sum(
            int(isbn[index]) * (1 if index % 2 == 0 else 3)
            for index in range(12)
        )
        expected_check_digit = (10 - checksum_total % 10) % 10
        if expected_check_digit != int(isbn[12]):
            raise gl.vm.UserError("ISBN-13 checksum is invalid")
        return isbn

    if len(isbn) == 10 and re.fullmatch(r"\d{9}[\dX]", isbn) is not None:
        digits = [
            10 if character == "X" else int(character)
            for character in isbn
        ]
        if sum((10 - index) * digit for index, digit in enumerate(digits)) % 11 != 0:
            raise gl.vm.UserError("ISBN-10 checksum is invalid")
        return isbn

    raise gl.vm.UserError("Enter a valid ISBN-10 or ISBN-13")


def _extract_names(entries):
    if not isinstance(entries, list):
        return None

    names = []
    for entry in entries[:12]:
        if not isinstance(entry, dict):
            return None
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        names.append(name.strip())

    return names


def _extract_book(payload_text: str, isbn: str):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    book_key = "ISBN:" + isbn
    book = payload.get(book_key)

    if book is None:
        return {
            "status": "NOT_FOUND",
            "isbn": isbn,
        }

    if not isinstance(book, dict):
        return None

    title = book.get("title")
    if not isinstance(title, str) or not title.strip():
        return {
            "status": "DATA_INCOMPLETE",
            "isbn": isbn,
        }

    authors = _extract_names(book.get("authors", []))
    publishers = _extract_names(book.get("publishers", []))
    if authors is None or publishers is None:
        return None

    publish_date = book.get("publish_date", "")
    if publish_date is None:
        publish_date = ""
    if not isinstance(publish_date, str):
        return None

    openlibrary_key = book.get("key", "")
    if not isinstance(openlibrary_key, str):
        return None

    return {
        "status": "OK",
        "isbn": isbn,
        "title": title.strip(),
        "authors": authors,
        "publishers": publishers,
        "publish_date": publish_date,
        "openlibrary_key": openlibrary_key,
    }


class BookCardLedger(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_book(self, isbn: str) -> u256:
        isbn = _clean_isbn(isbn)

        source_url = (
            "https://openlibrary.org/api/books?bibkeys=ISBN:"
            + isbn
            + "&format=json&jscmd=data"
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            book = _extract_book(response_text, isbn)
            if book is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            if book.get("status") == "OK":
                book["source_sha256"] = hashlib.sha256(
                    response_text.encode("utf-8")
                ).hexdigest()

            return _json(book)

        principle = (
            "Independently inspect the returned Open Library JSON. Both results must "
            "agree on status. For status OK, require exact agreement on ISBN, title, "
            "author names, publisher names, publication date, and Open Library key. "
            "For NOT_FOUND or DATA_INCOMPLETE, require agreement on ISBN. Ignore "
            "source hash differences only when all required book facts agree. Do not "
            "invent or infer bibliographic information."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        title = ""
        authors = []
        publishers = []
        publish_date = ""
        openlibrary_key = ""
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "NOT_FOUND"
                and observed.get("isbn") == isbn
            ):
                status = "NOT_FOUND"

            elif (
                observed_status == "DATA_INCOMPLETE"
                and observed.get("isbn") == isbn
            ):
                status = "DATA_INCOMPLETE"

            elif (
                observed_status == "OK"
                and observed.get("isbn") == isbn
                and isinstance(observed.get("title"), str)
                and bool(observed.get("title").strip())
                and isinstance(observed.get("authors"), list)
                and isinstance(observed.get("publishers"), list)
                and all(isinstance(name, str) for name in observed.get("authors"))
                and all(isinstance(name, str) for name in observed.get("publishers"))
                and isinstance(observed.get("publish_date"), str)
                and isinstance(observed.get("openlibrary_key"), str)
            ):
                status = "RECORDED"
                title = observed.get("title", "")
                authors = observed.get("authors", [])
                publishers = observed.get("publishers", [])
                publish_date = observed.get("publish_date", "")
                openlibrary_key = observed.get("openlibrary_key", "")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "isbn": isbn,
            "title": title,
            "authors": authors,
            "publishers": publishers,
            "publish_date": publish_date,
            "openlibrary_key": openlibrary_key,
            "source_name": "Open Library",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "Open Library is a community-maintained catalog. Book metadata may "
                "be incomplete or differ between editions. This record is informational "
                "and is not official proof of publication or ownership."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
