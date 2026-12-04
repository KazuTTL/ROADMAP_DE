from datetime import datetime
import math
from pathlib import Path
from typing import Any, Optional, Sequence

from .config import DATE_FORMAT, TABLE_SCHEMAS, TIMESTAMP_FORMAT, TableSchema


def normalize_cell(value: Any) -> str:
    """Chuan hoa gia tri o du lieu (tu CSV string hoac JSON scalar) thanh chuoi."""
    if value is None:
        return ""
    return str(value).strip()


def infer_table_name(
    file_path: Path,
    fieldnames: Sequence[str],
) -> tuple[Optional[str], list[str]]:
    """Nhan dien bang Olist tuong ung dua tren tap cot hoac ten file.

    Returns:
        Cap (table_name, missing_columns).
        - Neu khop day du cot bat buoc: (table_name, []).
        - Neu ten file goi y bang cu the nhung thieu cot: (table_name, missing_columns).
        - Neu khong nhan dien duoc: (None, []).
    """
    field_set = {col.strip() for col in fieldnames if col is not None}

    for schema in TABLE_SCHEMAS.values():
        if set(schema.required_columns).issubset(field_set):
            return schema.name, []

    stem_lower = file_path.stem.lower()
    for schema in TABLE_SCHEMAS.values():
        if any(hint in stem_lower for hint in schema.filename_hints):
            missing = [col for col in schema.required_columns if col not in field_set]
            return schema.name, missing

    return None, []


def _parse_int(raw: str) -> Optional[int]:
    """Chuyen chuoi hoac chuoi float dang '3.0' sang so nguyen neu hop le."""
    try:
        return int(raw)
    except ValueError:
        return None


def _validate_int_columns(
    row: dict[str, Any],
    columns: Sequence[str],
    empty_cols: set[str],
    allow_zero: bool,
    errors: list[str],
) -> None:
    """Kiem tra cac cot so nguyen (> 0 hoac >= 0)."""
    for col in columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        val = _parse_int(raw)
        if val is None:
            errors.append(f"{col} is not an integer")
        elif val < 0 or (not allow_zero and val == 0):
            bound = ">= 0" if allow_zero else "> 0"
            errors.append(f"{col} must be {bound}")


def _validate_float_columns(
    row: dict[str, Any],
    columns: Sequence[str],
    empty_cols: set[str],
    allow_zero: bool,
    errors: list[str],
) -> None:
    """Kiem tra cac cot so thuc huu han (> 0 hoac >= 0)."""
    for col in columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        try:
            val = float(raw)
        except ValueError:
            errors.append(f"{col} is not a number")
            continue
        if not math.isfinite(val):
            errors.append(f"{col} is not a number")
        elif val < 0 or (not allow_zero and val == 0):
            bound = ">= 0" if allow_zero else "> 0"
            errors.append(f"{col} must be {bound}")


def _validate_datetime_columns(
    row: dict[str, Any],
    columns: Sequence[str],
    empty_cols: set[str],
    dt_format: str,
    errors: list[str],
) -> None:
    """Kiem tra cac cot ngay/gio theo dinh dang strptime cho truoc."""
    for col in columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        try:
            datetime.strptime(raw, dt_format)
        except ValueError:
            errors.append(f"{col} is invalid (expected {dt_format})")


def validate_row(
    row: dict[str, Any],
    schema: TableSchema,
    strict: bool = False,
    timestamp_format: str = TIMESTAMP_FORMAT,
    date_format: str = DATE_FORMAT,
    has_extra_columns: bool = False,
) -> list[str]:
    """Kiem tra tinh hop le cua mot ban ghi theo TableSchema cua Olist."""
    errors: list[str] = []

    required_non_empty = list(schema.non_empty_columns)
    if strict:
        required_non_empty.extend(schema.strict_required_values)

    empty_cols: set[str] = set()
    for col in required_non_empty:
        if not normalize_cell(row.get(col)):
            errors.append(f"{col} is empty")
            empty_cols.add(col)

    _validate_int_columns(row, schema.positive_int_columns, empty_cols, allow_zero=False, errors=errors)
    _validate_int_columns(row, schema.non_negative_int_columns, empty_cols, allow_zero=True, errors=errors)
    _validate_float_columns(row, schema.non_negative_float_columns, empty_cols, allow_zero=True, errors=errors)
    _validate_float_columns(row, schema.positive_float_columns, empty_cols, allow_zero=False, errors=errors)
    _validate_datetime_columns(row, schema.timestamp_columns, empty_cols, timestamp_format, errors)
    _validate_datetime_columns(row, schema.date_columns, empty_cols, date_format, errors)

    if has_extra_columns:
        errors.append("row has extra columns")

    return errors
