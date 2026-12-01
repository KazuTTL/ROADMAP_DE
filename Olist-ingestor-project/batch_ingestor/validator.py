from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Sequence

from .config import TABLE_SCHEMAS, TIMESTAMP_FORMAT, TableSchema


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


def validate_row(
    row: dict[str, Any],
    schema: TableSchema,
    strict: bool = False,
    timestamp_format: str = TIMESTAMP_FORMAT,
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

    for col in schema.positive_int_columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        val = _parse_int(raw)
        if val is None:
            errors.append(f"{col} is not an integer")
        elif val <= 0:
            errors.append(f"{col} must be > 0")

    for col in schema.non_negative_int_columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        val = _parse_int(raw)
        if val is None:
            errors.append(f"{col} is not an integer")
        elif val < 0:
            errors.append(f"{col} must be >= 0")

    for col in schema.non_negative_float_columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        try:
            val = float(raw)
            if val < 0:
                errors.append(f"{col} must be >= 0")
        except ValueError:
            errors.append(f"{col} is not a number")

    for col in schema.timestamp_columns:
        if col in empty_cols:
            continue
        raw = normalize_cell(row.get(col))
        if not raw:
            continue
        try:
            datetime.strptime(raw, timestamp_format)
        except ValueError:
            errors.append(f"{col} is invalid (expected {timestamp_format})")

    if has_extra_columns:
        errors.append("row has extra columns")

    return errors
