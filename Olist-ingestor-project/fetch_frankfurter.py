"""Script don gian keo ty gia lich su tu Frankfurter API cho Olist-ingestor-project.

Luong xu ly tuan tu tu tren xuong duoi (de doi chieu voi batch_ingestor/frankfurter.py):
1. Doc tham so dong lenh (base, target, khoang ngay start/end).
2. Chia khoang ngay thanh tung doan theo nam duong lich.
3. Goi HTTP GET toi Frankfurter API, kiem tra status_code != 200 va loi mang/JSON.
4. Luu nguyen ban raw JSON tung nam vao raw_api/frankfurter/.
5. Lam phang va khu trung theo ngay, xuat data/olist_exchange_rates_brl_usd.json.
"""

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import requests

BASE_URL = "https://api.frankfurter.dev/v1"
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = PROJECT_DIR / "data"
DEFAULT_RAW_API_DIR = PROJECT_DIR / "raw_api" / "frankfurter"


def main() -> int:
    # 1. Doc va kiem tra tham so CLI
    parser = argparse.ArgumentParser(
        description="Keo ty gia lich su tu Frankfurter API cho bo du lieu Olist."
    )
    parser.add_argument("--base", default="BRL", help="Dong tien goc (mac dinh: BRL).")
    parser.add_argument("--target", default="USD", help="Dong tien quy doi (mac dinh: USD).")
    parser.add_argument("--start-date", default="2016-09-01", help="Ngay bat dau YYYY-MM-DD.")
    parser.add_argument("--end-date", default="2018-10-31", help="Ngay ket thuc YYYY-MM-DD.")
    parser.add_argument("--timeout", type=float, default=10.0, help="Timeout moi request (giay).")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--raw-api-dir", type=Path, default=DEFAULT_RAW_API_DIR)
    args = parser.parse_args()

    base = args.base.strip().upper()
    target = args.target.strip().upper()
    if not base or not target or base == target:
        print("[LOI] --base va --target phai hop le va khong trung nhau.")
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

    # 2. Chia khoang ngay theo nam va chuan bi thu muc
    chunks = [
        (max(start_dt, date(year, 1, 1)), min(end_dt, date(year, 12, 31)))
        for year in range(start_dt.year, end_dt.year + 1)
    ]
    args.raw_api_dir.mkdir(parents=True, exist_ok=True)
    args.data_dir.mkdir(parents=True, exist_ok=True)

    headers = {"Accept": "application/json", "User-Agent": "OlistSimpleFetcher/0.1"}
    rates_by_date: dict[str, float] = {}

    print(f"[BAT DAU] Frankfurter {base} -> {target} | {start_dt}..{end_dt} ({len(chunks)} nam)")

    # 3-4. Goi API tung nam va luu raw JSON
    for chunk_start, chunk_end in chunks:
        endpoint = f"{BASE_URL}/{chunk_start.isoformat()}..{chunk_end.isoformat()}"
        try:
            resp = requests.get(
                endpoint,
                params={"base": base, "symbols": target},
                headers=headers,
                timeout=args.timeout,
            )
        except requests.exceptions.RequestException as exc:
            print(f"[LOI] {chunk_start}..{chunk_end}: Loi ket noi/HTTP: {exc}")
            return 1

        if resp.status_code != 200:
            print(f"[LOI] {chunk_start}..{chunk_end}: HTTP {resp.status_code} - {resp.text[:150]}")
            return 1

        try:
            payload = resp.json()
        except ValueError as exc:
            print(f"[LOI] {chunk_start}..{chunk_end}: JSON khong hop le: {exc}")
            return 1

        raw_file = args.raw_api_dir / f"rates_{base}_{target}_{chunk_start.year}.json"
        raw_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

        rates_map = payload.get("rates", {})
        for rate_date, values in rates_map.items():
            if target in values:
                rates_by_date[rate_date] = float(values[target])

        print(f"  Nam {chunk_start.year}: HTTP {resp.status_code} | {len(rates_map)} ngay | {raw_file.name}")

    # 5. Lam phang va xuat dataset JSON cho batch_ingestor / simple_pipeline
    records = [
        {
            "rate_date": rate_date,
            "base_currency": base,
            "target_currency": target,
            "rate": rates_by_date[rate_date],
        }
        for rate_date in sorted(rates_by_date)
    ]

    out_path = args.data_dir / f"olist_exchange_rates_{base.lower()}_{target.lower()}.json"
    dataset = {
        "source": "Frankfurter API",
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "base_currency": base,
        "target_currency": target,
        "requested_start_date": start_dt.isoformat(),
        "requested_end_date": end_dt.isoformat(),
        "total_records": len(records),
        "records": records,
    }
    out_path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[HOAN TAT] Luu {len(records)} ngay ty gia tai: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
