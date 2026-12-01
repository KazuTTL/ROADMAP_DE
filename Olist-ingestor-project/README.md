# Batch Ingestor (Olist Brazilian E-Commerce)

Hệ thống thu nạp, kiểm tra chất lượng dữ liệu hàng loạt từ nhiều tệp CSV và JSON trong thư mục, kết hợp CLI tham số hóa và xuất báo cáo tổng hợp dạng JSON.

## Cấu trúc thư mục

```
Batch-ingestor-project/
├── pyproject.toml
├── README.md
├── .gitignore
├── data/
│   ├── olist_customers_dataset.csv
│   ├── olist_orders_dataset.csv
│   ├── olist_order_items_dataset.csv
│   ├── olist_order_payments_dataset.csv
│   ├── olist_products_dataset.csv
│   └── sample_batch/               # Dữ liệu mẫu JSON, file rỗng và file lỗi
├── output/                         # File valid/invalid CSV và ingestion_report.json
├── batch_ingestor/
│   ├── __init__.py
│   ├── __main__.py                 # CLI entrypoint (python -m batch_ingestor)
│   ├── config.py                   # IngestConfig & TABLE_SCHEMAS cho 5 bảng Olist
│   ├── discovery.py                # Quét thư mục với pathlib
│   ├── readers.py                  # Đọc chuẩn hóa CSV / JSON và bắt lỗi cấu trúc
│   ├── validator.py                # Kiểm tra hợp lệ theo schema từng bảng
│   └── processor.py                # Điều phối xử lý batch và xuất báo cáo JSON
└── tests/
    ├── test_discovery_and_readers.py
    ├── test_validator.py
    └── test_processor_and_cli.py
```

## Cài đặt và khởi chạy

### 1. Cài đặt CLI ở chế độ editable (tùy chọn)
Từ thư mục gốc `Batch-ingestor-project`:

```bash
pip install -e . --no-build-isolation
```

Sau khi cài đặt, bạn có thể dùng lệnh `batch-ingestor` thay cho `python -m batch_ingestor`.

### 2. Các tham số CLI hỗ trợ

- `--input-dir`: Thư mục chứa dữ liệu đầu vào (mặc định: `data/`)
- `--output-dir`: Thư mục xuất kết quả (mặc định: `output/`)
- `-r`, `--recursive`: Quét đệ quy cả các thư mục con
- `--tables`: Danh sách bảng cần xử lý (`orders`, `order_items`, `payments`, `customers`, `products`)
- `--formats`: Chỉ định định dạng cần đọc (`csv`, `json`; mặc định đọc cả hai)
- `--max-rows`: Giới hạn số dòng đọc tối đa trên mỗi file (dùng khi test nhanh)
- `--strict`: Bắt buộc cả các trường nullable như ngày giao hàng hoặc mô tả sản phẩm phải có giá trị
- `--fail-fast`: Dừng ngay nếu gặp file rỗng hoặc lỗi cấu trúc (mặc định: ghi nhận lỗi và tiếp tục file khác)
- `--dry-run`: Chạy kiểm tra dữ liệu và thống kê, không ghi file ra `output/`
- `-v`, `--verbose`: Bật log chi tiết (`DEBUG`)

### 3. Biến môi trường hỗ trợ
- `INGEST_INPUT_DIR`
- `INGEST_OUTPUT_DIR`
- `INGEST_RECURSIVE` (`true`/`false`)
- `INGEST_STRICT` (`true`/`false`)

### 4. Ví dụ chạy với nhiều bộ tham số khác nhau

Chạy thử nhanh 1.000 dòng đầu mỗi file trong `data/`:

```bash
python -m batch_ingestor --max-rows 1000 --verbose
```

Quét đệ quy toàn bộ thư mục `data/` gồm cả `data/sample_batch/` (CSV + JSON + file rỗng/lỗi):

```bash
python -m batch_ingestor --recursive --max-rows 1000
```

Chỉ chạy trên `data/sample_batch/` ở chế độ `dry-run` và lọc riêng bảng `orders`, `payments`:

```bash
python -m batch_ingestor --input-dir data/sample_batch --tables orders payments --dry-run --verbose
```

## Chạy kiểm thử (Tests)

```bash
python -m unittest discover -s tests -v
```
