import csv
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .config import (
    DEFAULT_INPUT_FILE,
    DEFAULT_INVALID_FILE,
    DEFAULT_VALID_FILE,
    ERROR_REASON_COL,
    REQUIRED_COLUMNS
)
from .validator import validate_row


def process_orders(
    input_path: Union[str, Path] = DEFAULT_INPUT_FILE,
    valid_path: Union[str, Path] = DEFAULT_VALID_FILE,
    invalid_path: Union[str, Path] = DEFAULT_INVALID_FILE,
) -> Dict[str, Any]:
    """Xu ly tap tin orders CSV, phan loai thanh valid va invalid.

    Args:
        input_path: Duong dan file orders.csv dau vao.
        valid_path: Duong dan file ket qua hop le.
        invalid_path: Duong dan file ket qua khong hop le kem cot ly do loi.

    Returns:
        Dictionary chua ket qua tong ket xu ly.
    """
    input_file = Path(input_path)
    valid_file = Path(valid_path)
    invalid_file = Path(invalid_path)

    total_rows = 0
    valid_count = 0
    invalid_count = 0
    seen_order_ids: set[str] = set()
    status = "FAILED"
    output_started = False

    # Dam bao thu muc output ton tai truoc khi ghi
    valid_file.parent.mkdir(parents=True, exist_ok=True)
    invalid_file.parent.mkdir(parents=True, exist_ok=True)

    try:
        with open(input_file, mode="r", encoding="utf-8-sig", newline="") as infile:
            reader = csv.DictReader(infile)

            if not reader.fieldnames:
                print("Loi: File rong hoac khong co dong tieu de (header).")
                return {
                    "status": "FAILED",
                    "error": "empty_file_or_header",
                    "total_rows": 0,
                    "valid_count": 0,
                    "invalid_count": 0,
                }

            missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
            if missing:
                missing_str = ", ".join(sorted(missing))
                print(f"Loi: Thieu cot bat buoc: {missing_str}")
                return {
                    "status": "FAILED",
                    "error": f"missing_columns: {missing_str}",
                    "total_rows": 0,
                    "valid_count": 0,
                    "invalid_count": 0,
                }

            valid_fields = list(reader.fieldnames)
            invalid_fields = list(reader.fieldnames) + [ERROR_REASON_COL]

            with (
                open(valid_file, mode="w", encoding="utf-8", newline="") as vfile,
                open(invalid_file, mode="w", encoding="utf-8", newline="") as ifile,
            ):
                valid_writer = csv.DictWriter(vfile, fieldnames=valid_fields)
                invalid_writer = csv.DictWriter(ifile, fieldnames=invalid_fields)

                valid_writer.writeheader()
                invalid_writer.writeheader()
                output_started = True

                for row in reader:
                    total_rows += 1
                    extra = row.pop(None, None)
                    has_extra = extra is not None

                    errors = validate_row(
                        row=row,
                        seen_order_ids=seen_order_ids,
                        has_extra_columns=has_extra,
                    )

                    if not errors:
                        valid_writer.writerow(row)
                        valid_count += 1
                    else:
                        row[ERROR_REASON_COL] = "; ".join(errors)
                        invalid_writer.writerow(row)
                        invalid_count += 1

        status = "SUCCESS"

    except UnicodeDecodeError:
        print(f"Loi: File '{input_file}' khong phai ma hoa UTF-8 hop le.")
    except FileNotFoundError as e:
        print(f"Loi: Khong tim thay '{e.filename}'.")
    except OSError as e:
        print(f"Loi he thong tep (I/O): {e}")
    finally:
        if status != "SUCCESS" and output_started:
            valid_file.unlink(missing_ok=True)
            invalid_file.unlink(missing_ok=True)
            print("Da xoa file output do dang.")

        print("=== TOM TAT XU LY ORDERS ===")
        print(f"Trang thai          : {status}")
        print(f"Tong so dong da doc : {total_rows}")
        print(f"So dong hop le      : {valid_count}")
        print(f"So dong loi         : {invalid_count}")

    return {
        "status": status,
        "total_rows": total_rows,
        "valid_count": valid_count,
        "invalid_count": invalid_count,
    }
