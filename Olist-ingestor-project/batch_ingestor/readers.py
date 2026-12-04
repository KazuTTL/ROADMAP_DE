from contextlib import contextmanager
import csv
from itertools import islice
import json
from pathlib import Path
from typing import Any, Iterator, Optional

JSON_RECORD_KEYS = (
    "records",
    "data",
    "items",
    "orders",
    "payments",
    "customers",
    "products",
    "exchange_rates",
)


class FileReadError(Exception):
    """Loi co cau truc khi doc hoac parse file dau vao."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _extract_json_records(payload: Any) -> list[dict[str, Any]]:
    """Trich xuat danh sach dictionary tu cau truc JSON da parse."""
    raw_list: Optional[list[Any]] = None

    if isinstance(payload, list):
        raw_list = payload
    elif isinstance(payload, dict):
        for key in JSON_RECORD_KEYS:
            candidate = payload.get(key)
            if isinstance(candidate, list):
                raw_list = candidate
                break

    if raw_list is None:
        raise FileReadError(
            "invalid_json_structure",
            "JSON phai la mot mang object hoac object chua danh sach ban ghi.",
        )

    if not raw_list:
        raise FileReadError("empty_records", "File JSON khong chua ban ghi nao.")

    if not all(isinstance(item, dict) for item in raw_list):
        raise FileReadError(
            "invalid_json_structure",
            "Moi phan tu trong danh sach JSON phai la mot object (dict).",
        )

    return raw_list


def _collect_json_fieldnames(records: list[dict[str, Any]]) -> list[str]:
    """Thu thap danh sach ten cot theo thu tu xuat hien trong cac ban ghi JSON."""
    seen: dict[str, None] = {}
    for rec in records:
        for key in rec.keys():
            if key not in seen:
                seen[str(key)] = None
    return list(seen.keys())


def _iter_csv_rows(reader: csv.DictReader, max_rows: Optional[int]) -> Iterator[dict[str, Any]]:
    """Bo boc iterator cho DictReader de bat loi decode/CSV giua chừng."""
    limited = islice(reader, max_rows) if max_rows is not None else reader
    try:
        for row in limited:
            yield row
    except UnicodeDecodeError as exc:
        raise FileReadError("unicode_decode_error", f"Loi ma hoa UTF-8 khi doc CSV: {exc}") from exc
    except csv.Error as exc:
        raise FileReadError("csv_parse_error", f"Loi dinh dang CSV: {exc}") from exc


@contextmanager
def open_record_stream(
    file_path: Path,
    max_rows: Optional[int] = None,
) -> Iterator[tuple[list[str], Iterator[dict[str, Any]]]]:
    """Mo luong doc ban ghi chuan hoa tu file CSV hoac JSON.

    Yields:
        Cap (fieldnames, rows_iterator).

    Raises:
        FileReadError: Khi file rong, sai dinh dang, sai ma hoa hoac khong ho tro.
    """
    path = Path(file_path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise FileReadError("os_error", f"Khong the truy cap file '{path}': {exc}") from exc

    if size == 0:
        raise FileReadError("empty_file", f"File rong (0 byte): '{path.name}'.")

    suffix = path.suffix.lower()

    if suffix == ".csv":
        try:
            with open(path, mode="r", encoding="utf-8-sig", newline="") as infile:
                reader = csv.DictReader(infile)
                fieldnames = reader.fieldnames
                if not fieldnames or all(not (col or "").strip() for col in fieldnames):
                    raise FileReadError(
                        "empty_csv_header",
                        f"File CSV '{path.name}' rong hoac thieu dong tieu de.",
                    )
                yield list(fieldnames), _iter_csv_rows(reader, max_rows)
        except UnicodeDecodeError as exc:
            raise FileReadError(
                "unicode_decode_error",
                f"File '{path.name}' khong phai ma hoa UTF-8 hop le.",
            ) from exc
        except csv.Error as exc:
            raise FileReadError(
                "csv_parse_error",
                f"Loi doc CSV trong '{path.name}': {exc}",
            ) from exc
        except OSError as exc:
            raise FileReadError("os_error", f"Loi I/O khi doc '{path.name}': {exc}") from exc
        return

    if suffix == ".json":
        try:
            raw_text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:
            raise FileReadError(
                "unicode_decode_error",
                f"File '{path.name}' khong phai ma hoa UTF-8 hop le.",
            ) from exc
        except OSError as exc:
            raise FileReadError("os_error", f"Loi I/O khi doc '{path.name}': {exc}") from exc

        if not raw_text.strip():
            raise FileReadError("empty_file", f"File JSON '{path.name}' chi chua khoang trang.")

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise FileReadError(
                "malformed_json",
                f"File JSON '{path.name}' sai cu phap (dong {exc.lineno}, cot {exc.colno}).",
            ) from exc

        records = _extract_json_records(payload)
        if max_rows is not None:
            records = records[:max_rows]
        fieldnames = _collect_json_fieldnames(records)
        yield fieldnames, iter(records)
        return

    raise FileReadError("unsupported_format", f"Khong ho tro dinh dang '{suffix}'.")


def read_records(
    file_path: Path,
    max_rows: Optional[int] = None,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Doc toan bo ban ghi tu CSV hoac JSON thanh danh sach trong bo nho."""
    with open_record_stream(file_path, max_rows=max_rows) as (fieldnames, rows_iter):
        return fieldnames, list(rows_iter)
