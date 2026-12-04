# Ngữ cảnh dự án — Olist-ingestor-project

> Tệp này tóm tắt toàn bộ trạng thái hiện tại của dự án để AI (hoặc người dùng) ở phiên làm việc mới chỉ cần đọc tệp này là nắm được đầy đủ ngữ cảnh, kiến trúc, môi trường và quy ước làm việc.

---

## 1. Mục tiêu & Bối cảnh
- **Dự án:** `Olist-ingestor-project` (trước đây là `Batch-ingestor-project`, Phase 6 — Python for Data Engineering).
- **Chủ đề kết hợp:**
  1. **Reusable utilities & CLI basics:** Cấu hình tách biệt, hàm tiện ích tái sử dụng, CLI `argparse` tham số hóa.
  2. **CSV / JSON / pathlib:** Quét thư mục đa cấp bằng `pathlib`, đọc chuẩn hóa CSV và JSON, xử lý êm file rỗng/hỏng cấu trúc, xuất dữ liệu theo bảng và báo cáo JSON.
  3. **APIs with requests:** Kéo tỷ giá lịch sử `BRL -> USD` từ Frankfurter API theo từng năm, lưu raw JSON tách biệt và làm phẳng vào luồng batch ingestion cho Olist.
- **Bộ dữ liệu:** Olist Brazilian E-Commerce (5 tệp CSV gốc trong `data/`), dữ liệu tỷ giá `data/olist_exchange_rates_brl_usd.json` (từ Frankfurter API) kết hợp dữ liệu mẫu lỗi/JSON trong `data/sample_batch/`.
- **Bối cảnh người dùng:** Đã đọc hiểu hoàn toàn phiên bản đơn giản chạy thẳng từ trên xuống tại `simple_pipeline.py` và `Api-ingestor-project/simple_api_fetch.py`, chuyển sang đọc sâu kiến trúc package `batch_ingestor/`. Khi giải thích code mới hoặc mở rộng tính năng, ưu tiên giải thích rõ luồng dữ liệu và cú pháp cụ thể.

---

## 2. Cấu trúc thư mục hiện tại

```text
Olist-ingestor-project/
├── pyproject.toml                  # Cấu hình package batch-ingestor & script CLI (dependencies: requests)
├── README.md                       # Hướng dẫn sử dụng và danh sách tham số CLI
├── .gitignore                      # Bỏ qua output/*, raw_api/* (trừ .gitkeep), __pycache__, venv
├── fetch_frankfurter.py            # Phiên bản đơn giản kéo Frankfurter API (đối chiếu với batch_ingestor/frankfurter.py)
├── simple_pipeline.py              # Phiên bản viết thẳng không yield/ExitStack/dataclass
├── Implement/
│   ├── CONTEXT.md                  # Tệp ngữ cảnh tổng quan liên phiên (tệp này)
│   ├── 20261127.md                 # Nhật ký dựng package, test và chạy full Olist
│   ├── 20261130.md                 # Nhật ký trace dữ liệu thật & tạo simple_pipeline.py
│   └── 20261201.md                 # Nhật ký tích hợp Frankfurter API & bảng exchange_rates
├── raw_api/
│   ├── .gitkeep
│   └── frankfurter/                # Raw JSON gốc theo từng năm từ Frankfurter API
├── data/
│   ├── olist_customers_dataset.csv       # 99.441 dòng
│   ├── olist_orders_dataset.csv          # 99.441 dòng
│   ├── olist_order_items_dataset.csv     # 112.650 dòng
│   ├── olist_order_payments_dataset.csv  # 103.886 dòng
│   ├── olist_products_dataset.csv        # 32.951 dòng
│   ├── olist_exchange_rates_brl_usd.json # 555 ngày tỷ giá BRL -> USD (2016-09-01..2018-10-31)
│   └── sample_batch/                     # Tập dữ liệu test JSON + file rỗng/lỗi
│       ├── orders_api.json               # JSON array (2 valid, 2 invalid)
│       ├── payments_wrapped.json         # JSON wrapped dict {"records": [...]} (2 valid, 1 invalid)
│       ├── empty.csv                     # File CSV không có header
│       ├── empty.json                    # File JSON chỉ có khoảng trắng
│       ├── malformed.json                # JSON sai cú pháp
│       ├── missing_cols.csv              # CSV không khớp schema Olist
│       └── notes.txt                     # File khác định dạng (bị discovery bỏ qua)
├── output/
│   ├── .gitkeep
│   ├── *_valid.csv / *_invalid.csv       # Output theo 6 bảng từ batch_ingestor
│   ├── ingestion_report.json             # Báo cáo tổng hợp của batch_ingestor
│   └── simple/                           # Output tách riêng của simple_pipeline.py
├── batch_ingestor/
│   ├── __init__.py                 # Export API chính
│   ├── __main__.py                 # CLI entrypoint (argparse + logging + --fetch-rates)
│   ├── config.py                   # IngestConfig (dataclass + env) & TABLE_SCHEMAS
│   ├── discovery.py                # Quét thư mục với pathlib (discover_files)
│   ├── frankfurter.py              # Client kéo tỷ giá Frankfurter API (fetch_exchange_rates)
│   ├── readers.py                  # Đọc stream CSV/JSON (open_record_stream, FileReadError)
│   ├── validator.py                # infer_table_name & validate_row theo TableSchema
│   └── processor.py                # ingest_folder (điều phối, ExitStack, JSON report)
└── tests/
    ├── test_discovery_and_readers.py
    ├── test_frankfurter.py
    ├── test_validator.py
    └── test_processor_and_cli.py
```

---

## 3. Ánh xạ logic nhanh (`simple_pipeline.py` / `fetch_frankfurter.py` -> `batch_ingestor/`)
- `fetch_frankfurter.py` -> `frankfurter.py` (`fetch_exchange_rates`, `split_date_range_by_year`, `FrankfurterAPIError`).
- `SCHEMAS` -> `config.py` (`TABLE_SCHEMAS` dùng `TableSchema(frozen=True)`, lưu ý đặt `"order_items"` trước `"orders"`).
- `argparse` -> `__main__.py` (`build_parser`, `parse_args`, `config_from_args`, `main`).
- Quét thư mục `.csv`/`.json` -> `discovery.py` (`discover_files`).
- Đọc CSV/JSON & bắt file rỗng/lỗi -> `readers.py` (`open_record_stream` dùng `@contextmanager` + `yield` + `islice`, `FileReadError`).
- Nhận diện bảng & validate từng dòng -> `validator.py` (`infer_table_name`, `validate_row`).
- Vòng lặp xử lý + ghi file + xuất JSON report -> `processor.py` (`ingest_folder` dùng `ExitStack` ghi trực tiếp ra đĩa).

### Lưu ý đặc thù của 6 bảng Olist (`TABLE_SCHEMAS`)
- `orders`: `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date` được phép rỗng tự nhiên (chỉ bắt buộc khi bật `--strict`).
- `order_items`: kiểm tra `order_item_id > 0`, `price >= 0`, `freight_value >= 0`, `shipping_limit_date`.
- `payments`: kiểm tra `payment_sequential > 0`, `payment_installments >= 0`, `payment_value >= 0`.
- `customers`: bắt buộc cả 5 cột không rỗng.
- `products`: tên cột gốc Kaggle là `product_name_lenght`, `product_description_lenght`; các cột thuộc tính/kích thước được phép rỗng tự nhiên (chỉ bắt buộc khi `--strict`).
- `exchange_rates`: kiểm tra `rate_date` theo định dạng `%Y-%m-%d` và `rate > 0`; dữ liệu đến từ Frankfurter API (chỉ có ngày giao dịch ngân hàng, không có thứ 7/Chủ nhật).

---

## 4. Môi trường & Lệnh chạy chuẩn

- **Hệ điều hành:** Windows (PowerShell).
- **Python venv:** `c:\Users\Tien Loc\Downloads\raw-data\venv\Scripts\python.exe` (Python 3.11.5, đã cài `requests`).
- **Trạng thái cài đặt:** Chưa cài `pytest` trong `venv` (dùng `unittest` chuẩn); chưa chạy `pip install -e . --no-build-isolation` cho `batch-ingestor` (hiện chạy qua `python -m batch_ingestor` từ thư mục gốc `Olist-ingestor-project`).

Các lệnh thường dùng (đứng tại `Olist-ingestor-project`):
```powershell
# Chạy toàn bộ unit tests (mock HTTP, không cần mạng)
..\venv\Scripts\python.exe -m unittest discover -s tests -v

# Kéo tỷ giá BRL -> USD từ Frankfurter API và ingest riêng bảng exchange_rates
..\venv\Scripts\python.exe -m batch_ingestor --fetch-rates --tables exchange_rates --verbose

# Chạy thử nhanh trên sample_batch (không ghi file)
..\venv\Scripts\python.exe -m batch_ingestor --input-dir data/sample_batch --tables orders payments --dry-run --verbose

# Chạy toàn bộ dữ liệu Olist + exchange_rates + sample_batch
..\venv\Scripts\python.exe -m batch_ingestor --recursive

# Chạy bản đơn giản kéo tỷ giá & pipeline giới hạn 100 dòng/file (xuất vào output/simple)
..\venv\Scripts\python.exe fetch_frankfurter.py
..\venv\Scripts\python.exe simple_pipeline.py --recursive --max-rows 100
```

---

## 5. Trạng thái hiện tại & Quy ước làm việc
- **Trạng thái đã kiểm chứng:**
  - Package `batch_ingestor`: 19/19 unit tests đạt (`0.904s`); `--fetch-rates --tables exchange_rates` kéo thành công 555 ngày tỷ giá BRL -> USD; chạy full `--recursive` xử lý 12 file (8 thành công, 4 file lỗi/rỗng bỏ qua an toàn, 1 file `.txt` bị lọc), tổng 448.931 dòng (448.928 hợp lệ, 3 lỗi từ `sample_batch`).
  - Script `fetch_frankfurter.py` & `simple_pipeline.py`: kéo thành công 555 ngày tỷ giá và chạy `--recursive --max-rows 100` (604 hợp lệ, 3 lỗi, xuất vào `output/simple/`).
- **Quy ước của người dùng (bắt buộc tuân thủ):**
  - Không chèn emoji vào mã nguồn, README hay tài liệu Markdown.
  - Không tự động chạy các lệnh `git`.
  - Không tự động mở trình duyệt hay chạy script tự động hóa UI.
  - Kiểm thử qua terminal và đọc log/output.
- **Lịch sử chi tiết:** Xem thêm `Implement/20261127.md`, `Implement/20261130.md` và `Implement/20261201.md`.
