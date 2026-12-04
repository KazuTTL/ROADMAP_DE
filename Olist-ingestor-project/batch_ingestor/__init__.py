"""Batch Ingestor package for Olist E-Commerce CSV and JSON pipelines."""

from .config import (
    BASE_DIR,
    DATE_FORMAT,
    DEFAULT_INPUT_DIR,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_RAW_API_DIR,
    REPORT_FILENAME,
    SUPPORTED_EXTENSIONS,
    TABLE_SCHEMAS,
    TIMESTAMP_FORMAT,
    IngestConfig,
    TableSchema,
)
from .discovery import DiscoveryResult, discover_files
from .frankfurter import FrankfurterAPIError, fetch_exchange_rates, split_date_range_by_year
from .processor import ingest_folder
from .readers import FileReadError, open_record_stream, read_records
from .validator import infer_table_name, validate_row

__version__ = "0.1.0"
__all__ = [
    "BASE_DIR",
    "DATE_FORMAT",
    "DEFAULT_INPUT_DIR",
    "DEFAULT_OUTPUT_DIR",
    "DEFAULT_RAW_API_DIR",
    "REPORT_FILENAME",
    "SUPPORTED_EXTENSIONS",
    "TABLE_SCHEMAS",
    "TIMESTAMP_FORMAT",
    "IngestConfig",
    "TableSchema",
    "DiscoveryResult",
    "discover_files",
    "FrankfurterAPIError",
    "fetch_exchange_rates",
    "split_date_range_by_year",
    "FileReadError",
    "open_record_stream",
    "read_records",
    "infer_table_name",
    "validate_row",
    "ingest_folder",
]
