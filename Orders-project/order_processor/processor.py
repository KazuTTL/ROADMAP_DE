from contextlib import ExitStack
import csv
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union

from .config import (
    ERROR_REASON_COL,
    ProcessingConfig,
    REQUIRED_COLUMNS,
)
from .validator import validate_row

logger = logging.getLogger(__name__)


def _build_result(
    status: str,
    total_rows: int = 0,
    valid_count: int = 0,
    invalid_count: int = 0,
    dry_run: bool = False,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """Tao dictionary ket qua thong ke chuan."""
    result: Dict[str, Any] = {
        "status": status,
        "total_rows": total_rows,
        "valid_count": valid_count,
        "invalid_count": invalid_count,
        "dry_run": dry_run,
    }
    if error is not None:
        result["error"] = error
    return result


def process_orders(
    input_path: Optional[Union[str, Path]] = None,
    valid_path: Optional[Union[str, Path]] = None,
    invalid_path: Optional[Union[str, Path]] = None,
    config: Optional[ProcessingConfig] = None,
) -> Dict[str, Any]:
    """Xu ly tap tin orders CSV, phan loai thanh valid va invalid.

    Args:
        input_path: Duong dan file orders.csv dau vao (ghi de config neu truyen).
        valid_path: Duong dan file ket qua hop le (ghi de config neu truyen).
        invalid_path: Duong dan file ket qua khong hop le (ghi de config neu truyen).
        config: Doi tuong ProcessingConfig chua toan bo tham so thuc thi.

    Returns:
        Dictionary chua ket qua tong ket xu ly.
    """
    cfg = config if config is not None else ProcessingConfig()
    if input_path is not None:
        cfg.input_path = Path(input_path)
    if valid_path is not None:
        cfg.valid_path = Path(valid_path)
    if invalid_path is not None:
        cfg.invalid_path = Path(invalid_path)

    total_rows = 0
    valid_count = 0
    invalid_count = 0
    seen_order_ids: set[str] = set()
    status = "FAILED"
    output_started = False
    error_code: Optional[str] = None

    logger.debug(
        "Bat dau xu ly voi cau hinh: input=%s, date_format=%s, min_qty=%d, "
        "min_price=%g, allow_duplicates=%s, dry_run=%s",
        cfg.input_path,
        cfg.date_format,
        cfg.min_quantity,
        cfg.min_price,
        cfg.allow_duplicates,
        cfg.dry_run,
    )

    try:
        with open(cfg.input_path, mode="r", encoding="utf-8-sig", newline="") as infile:
            reader = csv.DictReader(infile)

            if not reader.fieldnames:
                error_code = "empty_file_or_header"
                logger.error("Loi: File rong hoac khong co dong tieu de (header).")
                return _build_result("FAILED", dry_run=cfg.dry_run, error=error_code)

            missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
            if missing:
                missing_str = ", ".join(sorted(missing))
                error_code = f"missing_columns: {missing_str}"
                logger.error("Loi: Thieu cot bat buoc: %s", missing_str)
                return _build_result("FAILED", dry_run=cfg.dry_run, error=error_code)

            valid_fields = list(reader.fieldnames)
            invalid_fields = list(reader.fieldnames) + [ERROR_REASON_COL]

            with ExitStack() as stack:
                valid_writer = None
                invalid_writer = None

                if not cfg.dry_run:
                    cfg.valid_path.parent.mkdir(parents=True, exist_ok=True)
                    cfg.invalid_path.parent.mkdir(parents=True, exist_ok=True)

                    vfile = stack.enter_context(
                        open(cfg.valid_path, mode="w", encoding="utf-8", newline="")
                    )
                    ifile = stack.enter_context(
                        open(cfg.invalid_path, mode="w", encoding="utf-8", newline="")
                    )
                    valid_writer = csv.DictWriter(vfile, fieldnames=valid_fields)
                    invalid_writer = csv.DictWriter(ifile, fieldnames=invalid_fields)

                    valid_writer.writeheader()
                    invalid_writer.writeheader()
                    output_started = True
                else:
                    logger.info("Che do dry-run: chi kiem tra du lieu, khong ghi file output.")

                for row in reader:
                    total_rows += 1
                    extra = row.pop(None, None)

                    errors = validate_row(
                        row=row,
                        seen_order_ids=seen_order_ids,
                        date_format=cfg.date_format,
                        min_quantity=cfg.min_quantity,
                        min_price=cfg.min_price,
                        allow_duplicates=cfg.allow_duplicates,
                        has_extra_columns=extra is not None,
                    )

                    if not errors:
                        if valid_writer is not None:
                            valid_writer.writerow(row)
                        valid_count += 1
                    else:
                        reason = "; ".join(errors)
                        logger.debug(
                            "Dong %d (order_id=%s) khong hop le: %s",
                            total_rows,
                            row.get("order_id"),
                            reason,
                        )
                        if invalid_writer is not None:
                            row[ERROR_REASON_COL] = reason
                            invalid_writer.writerow(row)
                        invalid_count += 1

        status = "SUCCESS"

    except UnicodeDecodeError:
        error_code = "unicode_decode_error"
        logger.error("Loi: File '%s' khong phai ma hoa UTF-8 hop le.", cfg.input_path)
    except FileNotFoundError as e:
        error_code = "file_not_found"
        logger.error("Loi: Khong tim thay '%s'.", e.filename)
    except OSError as e:
        error_code = "os_error"
        logger.error("Loi he thong tep (I/O): %s", e)
    finally:
        if status != "SUCCESS" and output_started:
            cfg.valid_path.unlink(missing_ok=True)
            cfg.invalid_path.unlink(missing_ok=True)
            logger.warning("Da xoa file output do dang.")

        logger.info("=== TOM TAT XU LY ORDERS ===")
        logger.info("Trang thai          : %s", status)
        logger.info("Che do dry-run      : %s", cfg.dry_run)
        logger.info("Tong so dong da doc : %d", total_rows)
        logger.info("So dong hop le      : %d", valid_count)
        logger.info("So dong loi         : %d", invalid_count)

    return _build_result(
        status=status,
        total_rows=total_rows,
        valid_count=valid_count,
        invalid_count=invalid_count,
        dry_run=cfg.dry_run,
        error=error_code,
    )
