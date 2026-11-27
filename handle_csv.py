import csv
from datetime import datetime
from pathlib import Path

INPUT_FILE = Path("orders.csv")
VALID_FILE = Path("valid_orders.csv")
INVALID_FILE = Path("invalid_orders.csv")
REQUIRED_COLUMNS = {"order_id", "customer_id", "product", "quantity", "unit_price", "order_date"}

def validate_row(row: dict, seen_order_ids: set) -> list[str]:
    """Kiểm tra 1 dòng dữ liệu và trả về danh sách các lý do lỗi (nếu có)."""
    errors = []

    # 1. Kiểm tra các trường bắt buộc không được rỗng
    order_id = (row.get("order_id") or "").strip()
    customer_id = (row.get("customer_id") or "").strip()
    product = (row.get("product") or "").strip()

    if not order_id:
        errors.append("order_id is empty")
    if not customer_id:
        errors.append("customer_id is empty")
    if not product:
        errors.append("product is empty")

    # 2. Kiểm tra trùng lặp order_id (chỉ kiểm tra nếu order_id không rỗng)
    if order_id:
        if order_id in seen_order_ids:
            errors.append(f"duplicate order_id ({order_id})")
        else:
            seen_order_ids.add(order_id)

    # 3. Kiểm tra quantity: số nguyên và > 0
    qty_raw = (row.get("quantity") or "").strip()
    try:
        qty = int(qty_raw)
        if qty <= 0:
            errors.append("quantity must be greater than 0")
    except ValueError:
        errors.append("quantity is not an integer")

    # 4. Kiểm tra unit_price: số thực và >= 0
    price_raw = (row.get("unit_price") or "").strip()
    try:
        price = float(price_raw)
        if price < 0:
            errors.append("unit_price must be >= 0")
    except ValueError:
        errors.append("unit_price is not a number")

    # 5. Kiểm tra order_date: định dạng YYYY-MM-DD và là ngày có thật
    date_raw = (row.get("order_date") or "").strip()
    try:
        datetime.strptime(date_raw, "%Y-%m-%d")
    except ValueError:
        errors.append("order_date is invalid (expected YYYY-MM-DD)")

    return errors


def process_orders(input_path: Path, valid_path: Path, invalid_path: Path) -> None:
    total_rows = 0
    valid_count = 0
    invalid_count = 0
    seen_order_ids = set()
    status = "FAILED"        # mặc định là thất bại, chỉ đổi khi chạy trọn vẹn
    output_started = False   # đã tạo file output chưa?

    try:
        with open(input_path, mode="r", encoding="utf-8-sig", newline="") as infile:
            reader = csv.DictReader(infile)

            REQUIRED_COLUMNS = {"order_id", "customer_id", "product",
                                "quantity", "unit_price", "order_date"}

            if not reader.fieldnames:
                print("Lỗi: File rỗng hoặc không có dòng tiêu đề (header).")
                return

            missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
            if missing:
                print(f"Lỗi: thiếu cột bắt buộc: {', '.join(sorted(missing))}")
                return

            valid_fields = reader.fieldnames
            invalid_fields = reader.fieldnames + ["error_reason"]

            with (
                open(valid_path, mode="w", encoding="utf-8", newline="") as vfile,
                open(invalid_path, mode="w", encoding="utf-8", newline="") as ifile,
            ):
                valid_writer = csv.DictWriter(vfile, fieldnames=valid_fields)
                invalid_writer = csv.DictWriter(ifile, fieldnames=invalid_fields)

                valid_writer.writeheader()
                invalid_writer.writeheader()
                output_started = True

                for row in reader:
                    total_rows += 1
                    extra = row.pop(None, None)
                    errors = validate_row(row, seen_order_ids)

                    if extra is not None:
                        errors.append("row has extra columns")

                    if not errors:
                        valid_writer.writerow(row)
                        valid_count += 1
                    else:
                        row["error_reason"] = "; ".join(errors)
                        invalid_writer.writerow(row)
                        invalid_count += 1

        status = "SUCCESS"   # chỉ tới được dòng này khi mọi thứ ở trên chạy xong

    except UnicodeDecodeError:
        print(f"Lỗi: file '{input_path}' không phải mã hóa UTF-8.")
    except FileNotFoundError as e:
        print(f"Lỗi: không tìm thấy '{e.filename}'.")
    except OSError as e:
        print(f"Lỗi hệ thống tệp (I/O): {e}")
    finally:
        # Luôn chạy: thành công, return sớm, lỗi đã bắt, lỗi chưa bắt, hoặc Ctrl+C
        if status != "SUCCESS" and output_started:
            valid_path.unlink(missing_ok=True)
            invalid_path.unlink(missing_ok=True)
            print("Đã xóa file output dở dang.")

        print("=== TÓM TẮT XỬ LÝ ORDERS ===")
        print(f"Trạng thái          : {status}")
        print(f"Tổng số dòng đã đọc : {total_rows}")
        print(f"Số dòng hợp lệ      : {valid_count}")
        print(f"Số dòng lỗi         : {invalid_count}")

if __name__ == "__main__":
    process_orders(INPUT_FILE, VALID_FILE, INVALID_FILE)