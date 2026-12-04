from datetime import date, datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

import requests

from .config import (
    DEFAULT_INPUT_DIR,
    DEFAULT_RATE_END_DATE,
    DEFAULT_RATE_START_DATE,
    DEFAULT_RAW_API_DIR,
    FRANKFURTER_BASE_URL,
)

logger = logging.getLogger(__name__)


class FrankfurterAPIError(Exception):
    """Loi co cau truc khi keo ty gia tu Frankfurter API."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def split_date_range_by_year(start: date, end: date) -> list[tuple[date, date]]:
    """Chia khoang [start, end] thanh tung doan theo nam duong lich."""
    chunks: list[tuple[date, date]] = []
    for year in range(start.year, end.year + 1):
        chunk_start = max(start, date(year, 1, 1))
        chunk_end = min(end, date(year, 12, 31))
        chunks.append((chunk_start, chunk_end))
    return chunks


def fetch_exchange_rates(
    base_currency: str = "BRL",
    target_currency: str = "USD",
    start_date: str = DEFAULT_RATE_START_DATE,
    end_date: str = DEFAULT_RATE_END_DATE,
    input_dir: Path = DEFAULT_INPUT_DIR,
    raw_api_dir: Path = DEFAULT_RAW_API_DIR,
    base_url: str = FRANKFURTER_BASE_URL,
    timeout: float = 10.0,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Keo ty gia lich su tu Frankfurter API, luu raw JSON va xuat dataset cho Olist."""
    base = base_currency.strip().upper()
    target = target_currency.strip().upper()
    if not base or not target or base == target:
        raise FrankfurterAPIError(
            "invalid_currency",
            f"Cap tien te khong hop le: '{base}' -> '{target}'.",
        )

    try:
        start_dt = date.fromisoformat(start_date)
        end_dt = date.fromisoformat(end_date)
    except ValueError as exc:
        raise FrankfurterAPIError(
            "invalid_date_range",
            f"Dinh dang ngay khong hop le (can YYYY-MM-DD): {exc}",
        ) from exc

    if start_dt > end_dt:
        raise FrankfurterAPIError(
            "invalid_date_range",
            f"Ngay bat dau ({start_dt}) phai nho hon hoac bang ngay ket thuc ({end_dt}).",
        )

    headers = {
        "Accept": "application/json",
        "User-Agent": "OlistBatchIngestor/0.1",
    }
    date_chunks = split_date_range_by_year(start_dt, end_dt)
    records_by_date: dict[str, float] = {}
    raw_files: list[str] = []

    if not dry_run:
        raw_api_dir.mkdir(parents=True, exist_ok=True)
        input_dir.mkdir(parents=True, exist_ok=True)

    logger.info(
        "Dang keo ty gia Frankfurter %s -> %s (%s..%s, %d doan theo nam)...",
        base,
        target,
        start_dt,
        end_dt,
        len(date_chunks),
    )

    for chunk_start, chunk_end in date_chunks:
        endpoint = f"{base_url.rstrip('/')}/{chunk_start.isoformat()}..{chunk_end.isoformat()}"
        params = {"base": base, "symbols": target}

        try:
            response = requests.get(
                endpoint,
                params=params,
                headers=headers,
                timeout=timeout,
            )
        except requests.exceptions.Timeout as exc:
            raise FrankfurterAPIError(
                "timeout",
                f"Het thoi gian cho ({timeout}s) khi goi {endpoint}.",
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise FrankfurterAPIError(
                "request_error",
                f"Loi mang/HTTP khi goi {endpoint}: {exc}",
            ) from exc

        if response.status_code != 200:
            raise FrankfurterAPIError(
                f"http_{response.status_code}",
                f"Frankfurter tra ve HTTP {response.status_code}: {response.text[:200]}",
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise FrankfurterAPIError(
                "invalid_json",
                f"Phan hoi tu {endpoint} khong phai JSON hop le: {exc}",
            ) from exc

        rates_map = payload.get("rates") if isinstance(payload, dict) else None
        if not isinstance(rates_map, dict):
            raise FrankfurterAPIError(
                "invalid_payload",
                f"Phan hoi tu {endpoint} thieu object 'rates'.",
            )

        if not dry_run:
            raw_file = raw_api_dir / f"rates_{base}_{target}_{chunk_start.year}.json"
            raw_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            raw_files.append(str(raw_file))

        for rate_date, currency_values in rates_map.items():
            if isinstance(currency_values, dict) and target in currency_values:
                records_by_date[rate_date] = float(currency_values[target])

        logger.debug(
            "Frankfurter nam %d: HTTP %d (%d ngay giao dich)",
            chunk_start.year,
            response.status_code,
            len(rates_map),
        )

    flat_records = [
        {
            "rate_date": rate_date,
            "base_currency": base,
            "target_currency": target,
            "rate": records_by_date[rate_date],
        }
        for rate_date in sorted(records_by_date)
    ]

    if not flat_records:
        raise FrankfurterAPIError(
            "empty_rates",
            f"Khong nhan duoc du lieu ty gia nao cho {base} -> {target} trong khoang {start_dt}..{end_dt}.",
        )

    slug = f"{base.lower()}_{target.lower()}"
    dataset_path = input_dir / f"olist_exchange_rates_{slug}.json"
    if not dry_run:
        wrapped_payload = {
            "source": "Frankfurter API",
            "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
            "base_currency": base,
            "target_currency": target,
            "requested_start_date": start_dt.isoformat(),
            "requested_end_date": end_dt.isoformat(),
            "total_records": len(flat_records),
            "records": flat_records,
        }
        dataset_path.write_text(
            json.dumps(wrapped_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(
            "Da luu %d ban ghi ty gia %s -> %s tai: %s",
            len(flat_records),
            base,
            target,
            dataset_path,
        )

    return {
        "status": "SUCCESS",
        "base_currency": base,
        "target_currency": target,
        "start_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat(),
        "chunks_fetched": len(date_chunks),
        "total_records": len(flat_records),
        "raw_files": raw_files,
        "dataset_path": str(dataset_path) if not dry_run else None,
    }
