"""Script đơn giản thực hành gọi DummyJSON API bằng thư viện requests.

Luồng xử lý tuần tự từ trên xuống dưới:
1. Đọc tham số dòng lệnh (argparse).
2. Thiết lập HTTP headers và thư mục lưu raw JSON.
3. (Tùy chọn) Gọi thử một URL không tồn tại để kiểm chứng xử lý status code != 200.
4. Vòng lặp pagination (limit + skip) kéo toàn bộ trang dữ liệu và lưu từng trang.
5. Lưu tệp raw JSON tổng hợp kèm metadata lần chạy.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import requests

BASE_URL = "https://dummyjson.com"
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "output"


def main() -> int:
    # --- Bước 1: Đọc tham số từ CLI ---
    parser = argparse.ArgumentParser(
        description="Kéo dữ liệu phân trang từ DummyJSON API và lưu raw JSON."
    )
    parser.add_argument(
        "--resource",
        default="products",
        choices=["products", "users", "carts", "posts"],
        help="Tài nguyên DummyJSON cần kéo (mặc định: products).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Số bản ghi tối đa trên mỗi trang (mặc định: 30).",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="Giới hạn số trang cần kéo để test nhanh; 0 = kéo hết (mặc định: 0).",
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
        help="Thư mục lưu file raw JSON (mặc định: output/).",
    )
    parser.add_argument(
        "--test-non-200",
        action="store_true",
        help="Gọi thử endpoint không tồn tại để kiểm tra xử lý lỗi status != 200.",
    )
    args = parser.parse_args()

    if args.limit <= 0:
        print("[LOI] --limit phai la so nguyen duong.")
        return 1

    # --- Bước 2: Chuẩn bị thư mục output và HTTP headers ---
    pages_dir = args.output_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    headers = {
        "Accept": "application/json",
        "User-Agent": "ApiIngestorLearner/0.1",
    }

    # --- Bước 3: Kiểm thử tình huống non-200 (404 Not Found) nếu được bật ---
    if args.test_non_200:
        bad_url = f"{BASE_URL}/{args.resource}/999999"
        print(f"[TEST NON-200] Dang goi thu: {bad_url}")
        try:
            err_resp = requests.get(bad_url, headers=headers, timeout=args.timeout)
            if err_resp.status_code != 200:
                print(
                    f"[TEST NON-200] Nhan HTTP {err_resp.status_code} (khong crash). "
                    f"Noi dung: {err_resp.text[:150]}"
                )
            else:
                print(f"[TEST NON-200] Bat ngo nhan HTTP {err_resp.status_code}")
        except requests.exceptions.RequestException as exc:
            print(f"[TEST NON-200] Loi ket noi: {exc}")

    # --- Bước 4: Vòng lặp pagination kéo dữ liệu từ API ---
    endpoint = f"{BASE_URL}/{args.resource}"
    all_records: list[dict] = []
    skip = 0
    page = 0
    total_on_server: int | None = None
    had_error = False

    print(f"[BAT DAU] Nguon: {endpoint} | limit={args.limit} | max_pages={args.max_pages}")

    while True:
        page += 1
        params = {"limit": args.limit, "skip": skip}

        try:
            response = requests.get(
                endpoint,
                params=params,
                headers=headers,
                timeout=args.timeout,
            )
        except requests.exceptions.Timeout:
            print(f"[LOI] Trang {page}: Het thoi gian cho ({args.timeout}s).")
            had_error = True
            break
        except requests.exceptions.RequestException as exc:
            print(f"[LOI] Trang {page}: Loi mang/HTTP: {exc}")
            had_error = True
            break

        # Kiểm tra status code trước khi parse JSON
        if response.status_code != 200:
            print(
                f"[LOI] Trang {page}: Server tra ve HTTP {response.status_code}. "
                f"Body: {response.text[:200]}"
            )
            had_error = True
            break

        try:
            payload = response.json()
        except ValueError as exc:
            print(f"[LOI] Trang {page}: Phan hoi khong phai JSON hop le: {exc}")
            had_error = True
            break

        # Lưu nguyên vẹn raw JSON của từng trang
        page_file = pages_dir / f"{args.resource}_page_{page:03d}.json"
        with page_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        items = payload.get(args.resource, [])
        if total_on_server is None:
            total_on_server = int(payload.get("total", len(items)))

        print(
            f"  Trang {page:03d}: HTTP {response.status_code} | "
            f"skip={skip} | nhan {len(items)} ban ghi | da luu {page_file.name}"
        )

        if not items:
            break

        all_records.extend(items)
        skip += len(items)

        # Dừng khi đã kéo hết tổng số bản ghi hoặc đạt --max-pages
        if skip >= total_on_server:
            break
        if args.max_pages > 0 and page >= args.max_pages:
            print(f"[DUNG SOM] Da dat gioi han --max-pages={args.max_pages}.")
            break

    # --- Bước 5: Lưu file raw tổng hợp kèm metadata ---
    summary_payload = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "endpoint": endpoint,
        "resource": args.resource,
        "limit_per_page": args.limit,
        "pages_fetched": page if all_records else 0,
        "total_on_server": total_on_server,
        "total_fetched": len(all_records),
        "records": all_records,
    }

    combined_file = args.output_dir / f"{args.resource}_raw.json"
    with combined_file.open("w", encoding="utf-8") as f:
        json.dump(summary_payload, f, ensure_ascii=False, indent=2)

    print(
        f"[HOAN TAT] Da keo {len(all_records)}/{total_on_server} ban ghi "
        f"| File tong hop: {combined_file}"
    )

    if had_error and not all_records:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
