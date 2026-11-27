from dataclasses import dataclass, field
import os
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

# Gia tri mac dinh cho quy tac kiem tra
DATE_FORMAT = "%Y-%m-%d"
DEFAULT_MIN_QUANTITY = 1
DEFAULT_MIN_PRICE = 0.0


def _env_bool(var_name: str, default: bool = False) -> bool:
    """Doc gia tri boolean tu bien moi truong."""
    raw = os.getenv(var_name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class ProcessingConfig:
    """Cau hinh tham so cho mot lan chay xu ly don hang."""

    input_path: Path = DEFAULT_INPUT_FILE
    valid_path: Path = DEFAULT_VALID_FILE
    invalid_path: Path = DEFAULT_INVALID_FILE
    date_format: str = field(
        default_factory=lambda: os.getenv("ORDER_DATE_FORMAT", DATE_FORMAT)
    )
    min_quantity: int = field(
        default_factory=lambda: int(
            os.getenv("ORDER_MIN_QUANTITY", str(DEFAULT_MIN_QUANTITY))
        )
    )
    min_price: float = field(
        default_factory=lambda: float(
            os.getenv("ORDER_MIN_PRICE", str(DEFAULT_MIN_PRICE))
        )
    )
    allow_duplicates: bool = field(
        default_factory=lambda: _env_bool("ORDER_ALLOW_DUPLICATES", False)
    )
    dry_run: bool = False

    def __post_init__(self) -> None:
        self.input_path = Path(self.input_path)
        self.valid_path = Path(self.valid_path)
        self.invalid_path = Path(self.invalid_path)
