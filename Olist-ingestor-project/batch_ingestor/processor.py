from contextlib import ExitStack
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time
from typing import Any, Optional

from .config import (
    REPORT_FILENAME,
    TABLE_SCHEMAS,
    IngestConfig,
    TableSchema,
)
from .discovery import discover_files
from .frankfurter import FrankfurterAPIError, fetch_exchange_rates
from .readers import FileReadError, open_record_stream
from .validator import infer_table_name, normalize_cell, validate_row

logger = logging.getLogger(__name__)


@dataclass
class _TableWriters:
    valid_writer: csv.DictWriter
    invalid_writer: csv.DictWriter
    valid_path: Path
    invalid_path: Path


def _get_or_open_writers(
    table_name: str,
    schema: TableSchema,
    output_dir: Path,
    stack: ExitStack,
    writers_map: dict[str, _TableWriters],
) -> _TableWriters:
    """Mo va luu cache cap DictWriter cho moi bang Olist."""
    if table_name in writers_map:
        return writers_map[table_name]

    output_dir.mkdir(parents=True, exist_ok=True)
    valid_path = output_dir / f"{table_name}_valid.csv"
    invalid_path = output_dir / f"{table_name}_invalid.csv"

    valid_fields = list(schema.required_columns) + ["source_file"]
    invalid_fields = valid_fields + ["error_reason"]

    vfile = stack.enter_context(open(valid_path, mode="w", encoding="utf-8", newline=""))
    ifile = stack.enter_context(open(invalid_path, mode="w", encoding="utf-8", newline=""))

    valid_writer = csv.DictWriter(vfile, fieldnames=valid_fields, extrasaction="ignore", restval="")
    invalid_writer = csv.DictWriter(ifile, fieldnames=invalid_fields, extrasaction="ignore", restval="")

    valid_writer.writeheader()
    invalid_writer.writeheader()

    pair = _TableWriters(
        valid_writer=valid_writer,
        invalid_writer=invalid_writer,
        valid_path=valid_path,
        invalid_path=invalid_path,
    )
    writers_map[table_name] = pair
    return pair


def _prepare_output_row(
    row: dict[str, Any],
    schema: TableSchema,
    source_file: str,
) -> dict[str, str]:
    """Chuan hoa ban ghi truoc khi ghi ra CSV dau ra."""
    cleaned = {col: normalize_cell(row.get(col)) for col in schema.required_columns}
    cleaned["source_file"] = source_file
    return cleaned


def _relative_label(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def ingest_folder(config: Optional[IngestConfig] = None) -> dict[str, Any]:
    """Quet thu muc dau vao, doc CSV/JSON, kiem tra hop le va xuat bao cao JSON."""
    cfg = config if config is not None else IngestConfig()
    start_ts = time.perf_counter()
    api_report: Optional[dict[str, Any]] = None
    api_failed = False

    if cfg.fetch_rates:
        try:
            api_report = fetch_exchange_rates(
                base_currency=cfg.rate_base,
                target_currency=cfg.rate_target,
                start_date=cfg.rate_start_date,
                end_date=cfg.rate_end_date,
                input_dir=cfg.input_dir,
                raw_api_dir=cfg.raw_api_dir,
                timeout=cfg.api_timeout,
                dry_run=cfg.dry_run,
            )
        except FrankfurterAPIError as exc:
            api_failed = True
            api_report = {
                "status": "FAILED",
                "error_code": exc.code,
                "error_message": exc.message,
                "base_currency": cfg.rate_base,
                "target_currency": cfg.rate_target,
                "start_date": cfg.rate_start_date,
                "end_date": cfg.rate_end_date,
            }
            logger.error("Loi keo ty gia Frankfurter [%s]: %s", exc.code, exc.message)
            if cfg.fail_fast:
                return {
                    "status": "FAILED",
                    "error": exc.message,
                    "api_ingestion": api_report,
                    "summary": {
                        "files_discovered": 0,
                        "files_ignored": 0,
                        "files_succeeded": 0,
                        "files_skipped": 0,
                        "files_failed": 0,
                        "total_rows": 0,
                        "valid_rows": 0,
                        "invalid_rows": 0,
                        "duration_seconds": round(time.perf_counter() - start_ts, 4),
                    },
                    "tables": {},
                    "files": [],
                    "ignored_files": [],
                }

    try:
        discovery = discover_files(
            input_dir=cfg.input_dir,
            extensions=cfg.allowed_extensions,
            recursive=cfg.recursive,
        )
    except (FileNotFoundError, NotADirectoryError) as exc:
        logger.error("Loi thu muc dau vao: %s", exc)
        return {
            "status": "FAILED",
            "error": str(exc),
            "api_ingestion": api_report,
            "summary": {
                "files_discovered": 0,
                "files_ignored": 0,
                "files_succeeded": 0,
                "files_skipped": 0,
                "files_failed": 0,
                "total_rows": 0,
                "valid_rows": 0,
                "invalid_rows": 0,
                "duration_seconds": round(time.perf_counter() - start_ts, 4),
            },
            "tables": {},
            "files": [],
            "ignored_files": [],
        }

    ignored_labels = [_relative_label(p, cfg.input_dir) for p in discovery.ignored_files]
    for ignored in ignored_labels:
        logger.debug("Bo qua file khong dung dinh dang: %s", ignored)

    selected_tables = {t.lower() for t in cfg.tables} if cfg.tables else None
    file_reports: list[dict[str, Any]] = []
    table_stats: dict[str, dict[str, Any]] = {}
    writers_map: dict[str, _TableWriters] = {}

    files_succeeded = 0
    files_skipped = 0
    files_failed = 0
    total_rows = 0
    total_valid = 0
    total_invalid = 0
    aborted = False

    with ExitStack() as stack:
        for file_path in discovery.matched_files:
            rel_name = _relative_label(file_path, cfg.input_dir)
            fmt = file_path.suffix.lower().lstrip(".")

            file_entry: dict[str, Any] = {
                "file": rel_name,
                "format": fmt,
                "table": None,
                "status": "FAILED",
                "rows_read": 0,
                "valid_rows": 0,
                "invalid_rows": 0,
                "error_code": None,
                "error_message": None,
            }

            try:
                with open_record_stream(file_path, max_rows=cfg.max_rows) as (fieldnames, rows_iter):
                    table_name, missing_cols = infer_table_name(file_path, fieldnames)

                    if table_name is None:
                        raise FileReadError(
                            "unknown_schema",
                            f"Khong nhan dien duoc schema Olist tu cac cot cua '{rel_name}'.",
                        )

                    file_entry["table"] = table_name

                    if missing_cols:
                        missing_str = ", ".join(missing_cols)
                        raise FileReadError(
                            "missing_columns",
                            f"Bang '{table_name}' thieu cot bat buoc: {missing_str}",
                        )

                    if selected_tables is not None and table_name not in selected_tables:
                        file_entry["status"] = "SKIPPED"
                        file_entry["error_code"] = "filtered_by_tables"
                        file_entry["error_message"] = "Khong nam trong danh sach --tables duoc chon."
                        files_skipped += 1
                        file_reports.append(file_entry)
                        logger.debug("Bo qua '%s' (bang '%s' khong duoc chon).", rel_name, table_name)
                        continue

                    schema = TABLE_SCHEMAS[table_name]
                    writers = (
                        None
                        if cfg.dry_run
                        else _get_or_open_writers(
                            table_name=table_name,
                            schema=schema,
                            output_dir=cfg.output_dir,
                            stack=stack,
                            writers_map=writers_map,
                        )
                    )

                    stats = table_stats.setdefault(
                        table_name,
                        {
                            "files_processed": 0,
                            "valid_rows": 0,
                            "invalid_rows": 0,
                            "valid_output": str(writers.valid_path) if writers else None,
                            "invalid_output": str(writers.invalid_path) if writers else None,
                        },
                    )
                    stats["files_processed"] += 1

                    file_rows = 0
                    file_valid = 0
                    file_invalid = 0

                    for row in rows_iter:
                        file_rows += 1
                        extra = row.pop(None, None)
                        errors = validate_row(
                            row=row,
                            schema=schema,
                            strict=cfg.strict,
                            has_extra_columns=extra is not None,
                        )
                        out_row = _prepare_output_row(row, schema, rel_name)

                        if not errors:
                            if writers is not None:
                                writers.valid_writer.writerow(out_row)
                            file_valid += 1
                        else:
                            reason = "; ".join(errors)
                            logger.debug("[%s] Dong %d loi: %s", rel_name, file_rows, reason)
                            if writers is not None:
                                out_row["error_reason"] = reason
                                writers.invalid_writer.writerow(out_row)
                            file_invalid += 1

                    file_entry["status"] = "SUCCESS"
                    file_entry["rows_read"] = file_rows
                    file_entry["valid_rows"] = file_valid
                    file_entry["invalid_rows"] = file_invalid

                    stats["valid_rows"] += file_valid
                    stats["invalid_rows"] += file_invalid

                    files_succeeded += 1
                    total_rows += file_rows
                    total_valid += file_valid
                    total_invalid += file_invalid

            except FileReadError as exc:
                file_entry["status"] = "FAILED"
                file_entry["error_code"] = exc.code
                file_entry["error_message"] = exc.message
                files_failed += 1
                logger.warning("Bo qua file loi '%s' [%s]: %s", rel_name, exc.code, exc.message)

                if cfg.fail_fast:
                    file_reports.append(file_entry)
                    aborted = True
                    logger.error("Dung som do co --fail-fast duoc bat.")
                    break

            file_reports.append(file_entry)

    duration = round(time.perf_counter() - start_ts, 4)
    overall_status = "FAILED" if (aborted or api_failed) else "SUCCESS"

    report: dict[str, Any] = {
        "run_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": overall_status,
        "config": {
            "input_dir": str(cfg.input_dir),
            "output_dir": str(cfg.output_dir),
            "recursive": cfg.recursive,
            "tables": list(cfg.tables) if cfg.tables else None,
            "formats": list(cfg.formats),
            "max_rows": cfg.max_rows,
            "strict": cfg.strict,
            "fail_fast": cfg.fail_fast,
            "dry_run": cfg.dry_run,
            "fetch_rates": cfg.fetch_rates,
        },
        "api_ingestion": api_report,
        "summary": {
            "files_discovered": len(discovery.matched_files),
            "files_ignored": len(ignored_labels),
            "files_succeeded": files_succeeded,
            "files_skipped": files_skipped,
            "files_failed": files_failed,
            "total_rows": total_rows,
            "valid_rows": total_valid,
            "invalid_rows": total_invalid,
            "duration_seconds": duration,
        },
        "tables": table_stats,
        "files": file_reports,
        "ignored_files": ignored_labels,
    }

    if not cfg.dry_run:
        cfg.output_dir.mkdir(parents=True, exist_ok=True)
        report_path = cfg.output_dir / REPORT_FILENAME
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        report["report_path"] = str(report_path)
        logger.info("Da ghi bao cao tong hop tai: %s", report_path)
    else:
        logger.info("Che do dry-run: khong ghi file output va bao cao JSON.")

    logger.info("=== TOM TAT BATCH INGESTION ===")
    logger.info("Trang thai     : %s", overall_status)
    logger.info("File tim thay  : %d (bo qua dinh dang khac: %d)", len(discovery.matched_files), len(ignored_labels))
    logger.info("File thanh cong: %d | File loi: %d | File loc bo: %d", files_succeeded, files_failed, files_skipped)
    logger.info("Tong dong doc  : %d (hop le: %d | loi: %d)", total_rows, total_valid, total_invalid)
    logger.info("Thoi gian chay : %.4fs", duration)

    return report
