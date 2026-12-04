import argparse
import logging
from pathlib import Path
import sys
from typing import Optional, Sequence

from .config import TABLE_SCHEMAS, IngestConfig
from .processor import ingest_folder


def configure_logging(verbose: bool = False) -> None:
    """Cau hinh logging cho CLI."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )


def build_parser(defaults: Optional[IngestConfig] = None) -> argparse.ArgumentParser:
    """Khoi tao ArgumentParser voi gia tri mac dinh tu IngestConfig."""
    cfg = defaults if defaults is not None else IngestConfig()

    parser = argparse.ArgumentParser(
        prog="batch-ingestor",
        description="Quet thu muc, doc va kiem tra du lieu CSV/JSON cho bo du lieu Olist.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=cfg.input_dir,
        help=f"Thu muc du lieu dau vao (mac dinh: {cfg.input_dir})",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=cfg.output_dir,
        help=f"Thu muc xuat ket qua va bao cao JSON (mac dinh: {cfg.output_dir})",
    )
    parser.add_argument(
        "-r",
        "--recursive",
        action="store_true",
        default=cfg.recursive,
        help="Quet de quy ca cac thu muc con",
    )
    parser.add_argument(
        "--tables",
        nargs="+",
        choices=sorted(TABLE_SCHEMAS.keys()),
        default=None,
        help="Chi xu ly cac bang duoc chon (mac dinh: tat ca)",
    )
    parser.add_argument(
        "--formats",
        nargs="+",
        choices=["csv", "json"],
        default=list(cfg.formats),
        help="Cac dinh dang file can doc (mac dinh: csv json)",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=cfg.max_rows,
        help="Gioi han so dong doc toi da moi file (mac dinh: doc het)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        default=cfg.strict,
        help="Bat buoc ca cac truong nullable phai co gia tri",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        default=cfg.fail_fast,
        help="Dung pipeline ngay khi gap file rong hoac sai cu phap",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=cfg.dry_run,
        help="Chay kiem tra va in thong ke, khong ghi file ra output",
    )
    parser.add_argument(
        "--fetch-rates",
        action="store_true",
        default=cfg.fetch_rates,
        help="Keo ty gia lich su tu Frankfurter API vao input-dir truoc khi ingest",
    )
    parser.add_argument(
        "--rate-base",
        default=cfg.rate_base,
        help=f"Dong tien goc cho Frankfurter API (mac dinh: {cfg.rate_base})",
    )
    parser.add_argument(
        "--rate-target",
        default=cfg.rate_target,
        help=f"Dong tien quy doi cho Frankfurter API (mac dinh: {cfg.rate_target})",
    )
    parser.add_argument(
        "--rate-start-date",
        default=cfg.rate_start_date,
        help=f"Ngay bat dau keo ty gia YYYY-MM-DD (mac dinh: {cfg.rate_start_date})",
    )
    parser.add_argument(
        "--rate-end-date",
        default=cfg.rate_end_date,
        help=f"Ngay ket thuc keo ty gia YYYY-MM-DD (mac dinh: {cfg.rate_end_date})",
    )
    parser.add_argument(
        "--api-timeout",
        type=float,
        default=cfg.api_timeout,
        help=f"Thoi gian cho toi da cho HTTP request tinh bang giay (mac dinh: {cfg.api_timeout})",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Hien thi log chi tiet (DEBUG)",
    )
    return parser


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Phan tich tham so dong lenh."""
    parser = build_parser()
    return parser.parse_args(argv)


def config_from_args(args: argparse.Namespace) -> IngestConfig:
    """Tao IngestConfig tu tham so CLI."""
    return IngestConfig(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        recursive=args.recursive,
        tables=tuple(args.tables) if args.tables else None,
        formats=tuple(args.formats),
        max_rows=args.max_rows,
        strict=args.strict,
        fail_fast=args.fail_fast,
        dry_run=args.dry_run,
        fetch_rates=args.fetch_rates,
        rate_base=args.rate_base,
        rate_target=args.rate_target,
        rate_start_date=args.rate_start_date,
        rate_end_date=args.rate_end_date,
        api_timeout=args.api_timeout,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Diem khoi chay chinh cua CLI."""
    args = parse_args(argv)
    configure_logging(verbose=args.verbose)
    config = config_from_args(args)

    report = ingest_folder(config=config)
    return 0 if report.get("status") == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
