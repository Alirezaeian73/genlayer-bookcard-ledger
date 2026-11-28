# BookCardLedger

BookCardLedger creates an on-chain bibliographic card for a book using its ISBN and metadata from Open Library.

It is a cataloging utility. It does not establish copyright, ownership, or official proof of publication.

## How it works

1. The caller provides an ISBN-10 or ISBN-13.
2. The contract validates the ISBN format and checksum.
3. The contract retrieves book metadata from the Open Library API.
4. Independent evaluations compare the ISBN, title, author names, publisher names, publication date, and Open Library key.
5. The contract stores the result, source URL, and response SHA-256 on-chain.

## Possible results

- `RECORDED`: Book metadata was found and stored.
- `NOT_FOUND`: Open Library did not return a record for the ISBN.
- `DATA_INCOMPLETE`: The returned book entry did not include a title.
- `SOURCE_UNAVAILABLE`: The API could not be reached.
- `UNCLEAR`: The response could not be reliably interpreted.

## Contract interface

### `record_book(isbn)`

Fetches and stores the book card. The function returns the record ID.

Example input:

    isbn: 9780451524935

### `get_record(record_id)`

Returns the stored record as a JSON string.

### `get_record_count()`

Returns the number of stored records.

## Data source

Open Library Books API:

`https://openlibrary.org/api/books?bibkeys=ISBN:{isbn}&format=json&jscmd=data`

Open Library is a community-maintained catalog. Metadata may be incomplete or differ between editions.

## Deployment and live check

- Contract address: [`0xD379Dc69d1d06aB1e2aD5b5543CF84410548580D`](https://explorer-studio.genlayer.com/address/0xD379Dc69d1d06aB1e2aD5b5543CF84410548580D)
- Deployment transaction: [`0x63b26798fdf4caa76dd3ce0db1012d8adfc28817a59b2df34e9fe2848825e8f9`](https://explorer-studio.genlayer.com/tx/0x63b26798fdf4caa76dd3ce0db1012d8adfc28817a59b2df34e9fe2848825e8f9)
- Live record transaction: [`0xe397ed195386509a8d173a31f17cb60865a2858e68e3fa8d7127d3b91aea5ae5`](https://explorer-studio.genlayer.com/tx/0xe397ed195386509a8d173a31f17cb60865a2858e3fa8d7127d3b91aea5ae5)

The live example recorded *1984* by George Orwell, published by Signet Classics in 1977. The record ID is `0`, and the source response SHA-256 is `47e37a7f70d3d21f0e54ea9b1530915211ef9225c244004e63a3a9149ad40324`.

## Run local tests

    python -m pip install -r requirements-dev.txt
    python -m pytest -q

## Disclaimer

Open Library metadata is community-maintained and may be incomplete or edition-specific. This record is informational and is not official proof of publication, copyright, or ownership.
