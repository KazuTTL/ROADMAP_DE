# Olist Ingestor (Olist Brazilian E-Commerce)

Hệ thống thu nạp, kiểm tra chất lượng dữ liệu hàng loạt từ nhiều tệp CSV/JSON và API tỷ giá Frankfurter, kết hợp CLI tham số hóa và xuất báo cáo tổng hợp dạng JSON.

## Cấu trúc thư mục

```text
Olist-ingestor-project/
├── pyproject.toml
├── README.md
├── .gitignore
├── fetch_frankfurter.py            # Script đơn giản kéo tỷ giá BRL -> USD từ Frankfurter API
├── simple_pipeline.py              # Script đơn giản chạy thẳng pipeline CSV/JSON
├── raw_api/
│   └── frankfurter/                # Raw JSON theo từng năm kéo từ Frankfurter API
├── data/
│   ├── olist_customers_dataset.csv
│   ├── olist_orders_dataset.csv
│   ├── olist_order_items_dataset.csv
│   ├── olist_order_payments_dataset.csv
│   ├── olist_products_dataset.csv
│   ├── olist_exchange_rates_brl_usd.json  # Dữ liệu tỷ giá đã làm phẳng cho Olist
│   └── sample_batch/               # Dữ liệu mẫu JSON, file rỗng và file lỗi
├── output/                         # File valid/invalid CSV và ingestion_report.json
├── batch_ingestor/
│   ├── __init__.py                 # Export API chính
│   ├── __main__.py                 # CLI entrypoint (python -m batch_ingestor)
│   ├── config.py                   # IngestConfig & TABLE_SCHEMAS cho 6 bảng Olist + tỷ giá
│   ├── discovery.py                # Quét thư mục với pathlib
│   ├── frankfurter.py              # Client kéo tỷ giá lịch sử từ Frankfurter API
│   ├── readers.py                  # Đọc chuẩn hóa CSV / JSON và bắt lỗi cấu trúc
│   ├── validator.py                # Kiểm tra hợp lệ theo schema từng bảng
│   └── processor.py                # Điều phối xử lý batch và xuất báo cáo JSON
└── tests/
    ├── test_discovery_and_readers.py
    ├── test_frankfurter.py
    ├── test_validator.py
    └── test_processor_and_cli.py
```

## Cài đặt và khởi chạy

### 1. Cài đặt CLI ở chế độ editable (tùy chọn)
Từ thư mục gốc `Olist-ingestor-project`:

```bash
pip install -e . --no-build-isolation
```

Sau khi cài đặt, bạn có thể dùng lệnh `batch-ingestor` thay cho `python -m batch_ingestor`.

### 2. Các tham số CLI hỗ trợ

- `--input-dir`: Thư mục chứa dữ liệu đầu vào (mặc định: `data/`)
- `--output-dir`: Thư mục xuất kết quả (mặc định: `output/`)
- `-r`, `--recursive`: Quét đệ quy cả các thư mục con
- `--tables`: Danh sách bảng cần xử lý (`orders`, `order_items`, `payments`, `customers`, `products`, `exchange_rates`)
- `--formats`: Chỉ định định dạng cần đọc (`csv`, `json`; mặc định đọc cả hai)
- `--max-rows`: Giới hạn số dòng đọc tối đa trên mỗi file (dùng khi test nhanh)
- `--strict`: Bắt buộc cả các trường nullable như ngày giao hàng hoặc mô tả sản phẩm phải có giá trị
- `--fail-fast`: Dừng ngay nếu gặp file rỗng hoặc lỗi cấu trúc (mặc định: ghi nhận lỗi và tiếp tục file khác)
- `--dry-run`: Chạy kiểm tra dữ liệu và thống kê, không ghi file ra `output/`
- `--fetch-rates`: Kéo tỷ giá lịch sử từ Frankfurter API vào `data/` trước khi ingest
- `--rate-base`, `--rate-target`: Đồng tiền gốc và đồng tiền quy đổi cho Frankfurter API (mặc định: `BRL` -> `USD`)
- `--rate-start-date`, `--rate-end-date`: Khoảng ngày `YYYY-MM-DD` khi kéo tỷ giá (mặc định: `2016-09-01` đến `2018-10-31`)
- `--api-timeout`: Thời gian chờ tối đa mỗi HTTP request tính bằng giây (mặc định: `10.0`)
- `-v`, `--verbose`: Bật log chi tiết (`DEBUG`)

### 3. Biến môi trường hỗ trợ
- `INGEST_INPUT_DIR`
- `INGEST_OUTPUT_DIR`
- `INGEST_RECURSIVE` (`true`/`false`)
- `INGEST_STRICT` (`true`/`false`)

### 4. Ví dụ chạy với nhiều bộ tham số khác nhau

Kéo tỷ giá BRL -> USD từ Frankfurter API và ingest riêng bảng `exchange_rates`:

```powershell
..\venv\Scripts\python.exe -m batch_ingestor --fetch-rates --tables exchange_rates --verbose
```

Chạy thử nhanh 1.000 dòng đầu mỗi file trong `data/`:

```powershell
..\venv\Scripts\python.exe -m batch_ingestor --max-rows 1000 --verbose
```

Quét đệ quy toàn bộ thư mục `data/` gồm cả `data/sample_batch/` (CSV + JSON + file rỗng/lỗi):

```powershell
..\venv\Scripts\python.exe -m batch_ingestor --recursive --max-rows 1000
```

Chỉ chạy trên `data/sample_batch/` ở chế độ `dry-run` và lọc riêng bảng `orders`, `payments`:

```powershell
..\venv\Scripts\python.exe -m batch_ingestor --input-dir data/sample_batch --tables orders payments --dry-run --verbose
```

## Chạy kiểm thử (Tests)

```powershell
..\venv\Scripts\python.exe -m unittest discover -s tests -v
```
