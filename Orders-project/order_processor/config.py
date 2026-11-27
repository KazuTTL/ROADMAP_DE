from pathlib import Path

# Thu muc goc cua du an
BASE_DIR = Path(__file__).resolve().parent.parent

# Thu muc du lieu dau vao va dau ra
DATA_DIR = BASE_DIR / "data"
OUTPUT_DIR = BASE_DIR / "output"

# Duong dan file mac dinh
DEFAULT_INPUT_FILE = DATA_DIR / "orders.csv"
DEFAULT_VALID_FILE = OUTPUT_DIR / "valid_orders.csv"
DEFAULT_INVALID_FILE = OUTPUT_DIR / "invalid_orders.csv"

# Cac cot bat buoc trong tap du lieu dau vao
REQUIRED_COLUMNS = {
    "order_id",
    "customer_id",
    "product",
    "quantity",
    "unit_price",
    "order_date",
}

# Ten cot mo ta ly do loi trong file invalid
ERROR_REASON_COL = "error_reason"

# Dinh dang ngay thang hop le
DATE_FORMAT = "%Y-%m-%d"
