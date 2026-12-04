from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_INPUT_DIR = BASE_DIR / "data"
DEFAULT_OUTPUT_DIR = BASE_DIR / "output"
DEFAULT_RAW_API_DIR = BASE_DIR / "raw_api" / "frankfurter"
SUPPORTED_EXTENSIONS = {".csv", ".json"}
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT = "%Y-%m-%d"
REPORT_FILENAME = "ingestion_report.json"
FRANKFURTER_BASE_URL = "https://api.frankfurter.dev/v1"
DEFAULT_RATE_START_DATE = "2016-09-01"
DEFAULT_RATE_END_DATE = "2018-10-31"


def _env_bool(var_name: str, default: bool = False) -> bool:
    """Doc gia tri boolean tu bien moi truong."""
    raw = os.getenv(var_name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class TableSchema:
    """Dinh nghia quy tac kiem tra cho mot bang du lieu Olist."""

    name: str
    required_columns: tuple[str, ...]
    non_empty_columns: tuple[str, ...]
    positive_int_columns: tuple[str, ...] = ()
    non_negative_int_columns: tuple[str, ...] = ()
    non_negative_float_columns: tuple[str, ...] = ()
    positive_float_columns: tuple[str, ...] = ()
    timestamp_columns: tuple[str, ...] = ()
    date_columns: tuple[str, ...] = ()
    strict_required_values: tuple[str, ...] = ()
    filename_hints: tuple[str, ...] = ()


TABLE_SCHEMAS: dict[str, TableSchema] = {
    "order_items": TableSchema(
        name="order_items",
        required_columns=(
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
        non_empty_columns=(
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ),
        positive_int_columns=("order_item_id",),
        non_negative_float_columns=("price", "freight_value"),
        timestamp_columns=("shipping_limit_date",),
        filename_hints=("order_items", "items"),
    ),
    "payments": TableSchema(
        name="payments",
        required_columns=(
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
        non_empty_columns=(
            "order_id",
            "payment_sequential",
            "payment_type",
            "payment_installments",
            "payment_value",
        ),
        positive_int_columns=("payment_sequential",),
        non_negative_int_columns=("payment_installments",),
        non_negative_float_columns=("payment_value",),
        filename_hints=("payments", "payment"),
    ),
    "orders": TableSchema(
        name="orders",
        required_columns=(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        non_empty_columns=(
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_estimated_delivery_date",
        ),
        timestamp_columns=(
            "order_purchase_timestamp",
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
            "order_estimated_delivery_date",
        ),
        strict_required_values=(
            "order_approved_at",
            "order_delivered_carrier_date",
            "order_delivered_customer_date",
        ),
        filename_hints=("orders", "order"),
    ),
    "customers": TableSchema(
        name="customers",
        required_columns=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
        non_empty_columns=(
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ),
        filename_hints=("customers", "customer"),
    ),
    "products": TableSchema(
        name="products",
        required_columns=(
            "product_id",
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        non_empty_columns=("product_id",),
        non_negative_int_columns=(
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        strict_required_values=(
            "product_category_name",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
        ),
        filename_hints=("products", "product"),
    ),
    "exchange_rates": TableSchema(
        name="exchange_rates",
        required_columns=(
            "rate_date",
            "base_currency",
            "target_currency",
            "rate",
        ),
        non_empty_columns=(
            "rate_date",
            "base_currency",
            "target_currency",
            "rate",
        ),
        positive_float_columns=("rate",),
        date_columns=("rate_date",),
        filename_hints=("exchange_rates", "frankfurter"),
    ),
}


@dataclass
class IngestConfig:
    """Cau hinh tham so cho mot lan chay pipeline batch ingestion."""

    input_dir: Path = field(
        default_factory=lambda: Path(os.getenv("INGEST_INPUT_DIR", str(DEFAULT_INPUT_DIR)))
    )
    output_dir: Path = field(
        default_factory=lambda: Path(os.getenv("INGEST_OUTPUT_DIR", str(DEFAULT_OUTPUT_DIR)))
    )
    recursive: bool = field(
        default_factory=lambda: _env_bool("INGEST_RECURSIVE", False)
    )
    tables: Optional[tuple[str, ...]] = None
    formats: tuple[str, ...] = ("csv", "json")
    max_rows: Optional[int] = None
    strict: bool = field(
        default_factory=lambda: _env_bool("INGEST_STRICT", False)
    )
    fail_fast: bool = False
    dry_run: bool = False
    fetch_rates: bool = False
    rate_base: str = "BRL"
    rate_target: str = "USD"
    rate_start_date: str = DEFAULT_RATE_START_DATE
    rate_end_date: str = DEFAULT_RATE_END_DATE
    raw_api_dir: Path = field(default_factory=lambda: DEFAULT_RAW_API_DIR)
    api_timeout: float = 10.0

    def __post_init__(self) -> None:
        self.input_dir = Path(self.input_dir)
        self.output_dir = Path(self.output_dir)
        self.raw_api_dir = Path(self.raw_api_dir)
        self.formats = tuple(fmt.lower().lstrip(".") for fmt in self.formats)
        self.rate_base = self.rate_base.strip().upper()
        self.rate_target = self.rate_target.strip().upper()

    @property
    def allowed_extensions(self) -> set[str]:
        """Tap hop cac phan mo rong file hop le co dau cham (vd {'.csv', '.json'})."""
        return {f".{fmt}" for fmt in self.formats}
