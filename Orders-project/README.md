# Order Processor

Hệ thống xử lý và kiểm tra tính hợp lệ của dữ liệu đơn hàng (Orders) dưới dạng Python package và CLI tham số hóa.

## Cấu trúc thư mục

```
Orders-project/
├── pyproject.toml
├── README.md
├── .gitignore
├── data/
│   ├── orders.csv              # Dữ liệu mẫu chuẩn YYYY-MM-DD
│   └── orders_vn.csv           # Dữ liệu mẫu định dạng ngày DD/MM/YYYY
├── output/                     # valid_orders.csv, invalid_orders.csv (không commit)
├── order_processor/
│   ├── __init__.py             # Khởi tạo package và export API chính
│   ├── __main__.py             # CLI entrypoint (python -m order_processor)
│   ├── config.py               # ProcessingConfig, đường dẫn, đọc biến môi trường
│   ├── validator.py            # Tiện ích validate_row tái sử dụng theo tham số
│   └── processor.py            # Điều phối đọc/ghi CSV, hỗ trợ dry-run và logging
└── tests/
    ├── test_validator.py
    └── test_processor_and_cli.py
```

## Cài đặt và khởi chạy

### 1. Cài đặt CLI ở chế độ editable (tùy chọn)
Từ thư mục gốc `Orders-project`:

```bash
pip install -e . --no-build-isolation
```

Sau khi cài đặt, bạn có thể gọi trực tiếp lệnh `order-processor` thay cho `python -m order_processor`.

### 2. Chạy với bộ tham số mặc định

```bash
python -m order_processor
```

### 3. Các tham số CLI hỗ trợ

- `-i`, `--input`: Đường dẫn file CSV đầu vào (mặc định: `data/orders.csv`)
- `--valid`: Đường dẫn file CSV kết quả hợp lệ (mặc định: `output/valid_orders.csv`)
- `--invalid`: Đường dẫn file CSV kết quả lỗi (mặc định: `output/invalid_orders.csv`)
- `--date-format`: Định dạng ngày hợp lệ (mặc định: `%Y-%m-%d`)
- `--min-quantity`: Số lượng tối thiểu hợp lệ (mặc định: `1`)
- `--min-price`: Đơn giá tối thiểu hợp lệ (mặc định: `0.0`)
- `--allow-duplicates`: Cho phép trùng `order_id`
- `--dry-run`: Chạy kiểm tra và in thống kê, không ghi file ra `output/`
- `-v`, `--verbose`: Bật log chi tiết từng dòng lỗi (`DEBUG`)

### 4. Cấu hình qua biến môi trường (tùy chọn)
Các biến môi trường sau sẽ tự động làm giá trị mặc định nếu không truyền cờ CLI:
- `ORDER_DATE_FORMAT`
- `ORDER_MIN_QUANTITY`
- `ORDER_MIN_PRICE`
- `ORDER_ALLOW_DUPLICATES` (`true`/`false`)

### 5. Ví dụ chạy với nhiều bộ tham số khác nhau

Kiểm tra dữ liệu ngày Việt Nam ở chế độ `dry-run` (không ghi file) kèm log chi tiết:

```bash
python -m order_processor --input data/orders_vn.csv --date-format "%d/%m/%Y" --dry-run --verbose
```

Cho phép trùng lặp `order_id` và yêu cầu số lượng tối thiểu là 2:

```bash
python -m order_processor --input data/orders_vn.csv --date-format "%d/%m/%Y" --allow-duplicates --min-quantity 2
```

## Chạy kiểm thử (Tests)

Chạy toàn bộ bộ test bằng `unittest`:

```bash
python -m unittest discover -s tests -v
```

Hoặc dùng `pytest` (nếu đã cài):

```bash
pytest tests/
```

## Quy tắc kiểm tra hợp lệ (Validation Rules)

1. Các trường bắt buộc (`order_id`, `customer_id`, `product`): không được để trống.
2. Mã đơn hàng (`order_id`): không được trùng lặp (trừ khi bật `--allow-duplicates`).
3. Số lượng (`quantity`): phải là số nguyên và `>= --min-quantity` (mặc định `1`).
4. Đơn giá (`unit_price`): phải là số thực và `>= --min-price` (mặc định `0.0`).
5. Ngày đặt hàng (`order_date`): đúng định dạng `--date-format` (mặc định `%Y-%m-%d`) và là ngày hợp lệ.
6. Số lượng cột: dữ liệu không được thừa cột so với header quy định.
