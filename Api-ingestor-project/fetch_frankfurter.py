"""Script kéo tỷ giá lịch sử từ Frankfurter API (BRL -> USD) phục vụ dữ liệu Olist.

Luồng xử lý tuần tự:
1. Đọc tham số CLI (base currency, target currency, khoảng ngày start/end).
2. Chia khoảng ngày theo từng năm (time-window chunking) để gọi API gọn và dễ lưu vết.
3. Gửi HTTP GET tới Frankfurter v1, xử lý status code != 200 và lỗi mạng/timeout.
4. Lưu từng file raw JSON theo năm, sau đó làm phẳng (flatten) thành JSON và CSV theo ngày.
"""

import argparse
import csv
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import requests

BASE_URL = "https://api.frankfurter.dev/v1"
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "output" / "frankfurter"


def split_date_range_by_year(start: date, end: date) -> list[tuple[date, date]]:
    """Chia khoảng [start, end] thành từng đoạn theo năm dương lịch."""
    chunks: list[tuple[date, date]] = []
    for year in range(start.year, end.year + 1):
        chunk_start = max(start, date(year, 1, 1))
        chunk_end = min(end, date(year, 12, 31))
        chunks.append((chunk_start, chunk_end))
    return chunks


def main() -> int:
    # --- Bước 1: Đọc và kiểm tra tham số CLI ---
    parser = argparse.ArgumentParser(
        description="Kéo tỷ giá lịch sử từ Frankfurter API cho bộ dữ liệu Olist."
    )
    parser.add_argument(
        "--base",
        default="BRL",
        help="Đồng tiền gốc (mặc định: BRL).",
    )
    parser.add_argument(
        "--target",
        default="USD",
        help="Đồng tiền quy đổi (mặc định: USD).",
    )
    parser.add_argument(
        "--start-date",
        default="2016-09-01",
        help="Ngày bắt đầu định dạng YYYY-MM-DD (mặc định: 2016-09-01, bao phủ Olist).",
    )
    parser.add_argument(
        "--end-date",
        default="2018-10-31",
        help="Ngày kết thúc định dạng YYYY-MM-DD (mặc định: 2018-10-31, bao phủ Olist).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Thời gian chờ tối đa mỗi HTTP request tính bằng giây (mặc định: 10.0).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Thư mục lưu dữ liệu tỷ giá (mặc định: output/frankfurter/).",
    )
    args = parser.parse_args()

    base_currency = args.base.strip().upper()
    target_currency = args.target.strip().upper()

    if base_currency == target_currency:
        print("[LOI] --base va --target khong duoc trung nhau.")
        return 1

    try:
        start_dt = date.fromisoformat(args.start_date)
        end_dt = date.fromisoformat(args.end_date)
    except ValueError as exc:
        print(f"[LOI] Dinh dang ngay khong hop le (can YYYY-MM-DD): {exc}")
        return 1

    if start_dt > end_dt:
        print("[LOI] --start-date phai nho hon hoac bang --end-date.")
        return 1

    # --- Bước 2: Chuẩn bị thư mục lưu trữ, headers và danh sách đoạn ngày ---
    pages_dir = args.output_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    headers = {
        "Accept": "application/json",
        "User-Agent": "ApiIngestorLearner/0.1",
    }
    date_chunks = split_date_range_by_year(start_dt, end_dt)
    records_by_date: dict[str, float] = {}

    print(
        f"[BAT DAU] Frankfurter {base_currency} -> {target_currency} "
        f"| {start_dt}..{end_dt} ({len(date_chunks)} doan theo nam)"
    )

    # --- Bước 3: Gọi API theo từng năm, bắt lỗi HTTP/mạng và lưu raw JSON ---
    for chunk_start, chunk_end in date_chunks:
        endpoint = f"{BASE_URL}/{chunk_start.isoformat()}..{chunk_end.isoformat()}"
        params = {"base": base_currency, "symbols": target_currency}

        try:
            response = requests.get(
                endpoint,
                params=params,
                headers=headers,
                timeout=args.timeout,
            )
        except requests.exceptions.Timeout:
            print(f"[LOI] {chunk_start}..{chunk_end}: Het thoi gian cho ({args.timeout}s).")
            return 1
        except requests.exceptions.RequestException as exc:
            print(f"[LOI] {chunk_start}..{chunk_end}: Loi mang/HTTP: {exc}")
            return 1

        if response.status_code != 200:
            print(
                f"[LOI] {chunk_start}..{chunk_end}: Server tra ve HTTP {response.status_code}. "
                f"Body: {response.text[:200]}"
            )
            return 1

        try:
            payload = response.json()
        except ValueError as exc:
            print(f"[LOI] {chunk_start}..{chunk_end}: Phan hoi khong phai JSON hop le: {exc}")
            return 1

        # Lưu nguyên vẹn raw JSON của từng năm
        chunk_file = pages_dir / f"rates_{base_currency}_{target_currency}_{chunk_start.year}.json"
        with chunk_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        rates_map = payload.get("rates", {})
        for rate_date, currency_values in rates_map.items():
            if target_currency in currency_values:
                records_by_date[rate_date] = float(currency_values[target_currency])

        print(
            f"  Nam {chunk_start.year}: HTTP {response.status_code} "
            f"| nhan {len(rates_map)} ngay giao dich | da luu {chunk_file.name}"
        )

    # --- Bước 4: Làm phẳng dữ liệu và xuất JSON + CSV cho bước Pandas ---
    flat_records = [
        {
            "rate_date": rate_date,
            "base_currency": base_currency,
            "target_currency": target_currency,
            "rate": records_by_date[rate_date],
        }
        for rate_date in sorted(records_by_date)
    ]

    slug = f"{base_currency.lower()}_{target_currency.lower()}"
    json_out = args.output_dir / f"exchange_rates_{slug}.json"
    csv_out = args.output_dir / f"exchange_rates_{slug}.csv"

    wrapped_payload = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": "Frankfurter API",
        "base_currency": base_currency,
        "target_currency": target_currency,
        "requested_start_date": start_dt.isoformat(),
        "requested_end_date": end_dt.isoformat(),
        "total_business_days": len(flat_records),
        "records": flat_records,
    }
    with json_out.open("w", encoding="utf-8") as f:
        json.dump(wrapped_payload, f, ensure_ascii=False, indent=2)

    with csv_out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["rate_date", "base_currency", "target_currency", "rate"],
        )
        writer.writeheader()
        writer.writerows(flat_records)

    first_date = flat_records[0]["rate_date"] if flat_records else None
    last_date = flat_records[-1]["rate_date"] if flat_records else None
    print(
        f"[HOAN TAT] Tong {len(flat_records)} ngay co ty gia ({first_date} -> {last_date}) "
        f"| JSON: {json_out} | CSV: {csv_out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
