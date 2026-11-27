import argparse
import logging
from pathlib import Path
import sys
from typing import Optional, Sequence

from .config import ProcessingConfig
from .processor import process_orders


def configure_logging(verbose: bool = False) -> None:
    """Cau hinh logging cho giao dien dong lenh."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )


def build_parser(defaults: Optional[ProcessingConfig] = None) -> argparse.ArgumentParser:
    """Khoi tao ArgumentParser voi cac gia tri mac dinh tu ProcessingConfig."""
    cfg = defaults if defaults is not None else ProcessingConfig()
    escaped_date_fmt = cfg.date_format.replace("%", "%%")

    parser = argparse.ArgumentParser(
        prog="order-processor",
        description="Xu ly va kiem tra tinh hop le cua du lieu Orders CSV.",
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        default=cfg.input_path,
        help=f"Duong dan file CSV dau vao (mac dinh: {cfg.input_path})",
    )
    parser.add_argument(
        "--valid",
        type=Path,
        default=cfg.valid_path,
        help=f"Duong dan file CSV ket qua hop le (mac dinh: {cfg.valid_path})",
    )
    parser.add_argument(
        "--invalid",
        type=Path,
        default=cfg.invalid_path,
        help=f"Duong dan file CSV ket qua loi (mac dinh: {cfg.invalid_path})",
    )
    parser.add_argument(
        "--date-format",
        type=str,
        default=cfg.date_format,
        help=f"Dinh dang ngay thang hop le (mac dinh: {escaped_date_fmt})",
    )
    parser.add_argument(
        "--min-quantity",
        type=int,
        default=cfg.min_quantity,
        help=f"So luong toi thieu hop le (mac dinh: {cfg.min_quantity})",
    )
    parser.add_argument(
        "--min-price",
        type=float,
        default=cfg.min_price,
        help=f"Don gia toi thieu hop le (mac dinh: {cfg.min_price})",
    )
    parser.add_argument(
        "--allow-duplicates",
        action="store_true",
        default=cfg.allow_duplicates,
        help="Cho phep trung lap order_id trong tap du lieu",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=cfg.dry_run,
        help="Chay kiem tra va in thong ke, khong ghi file output",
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


def config_from_args(args: argparse.Namespace) -> ProcessingConfig:
    """Tao doi tuong ProcessingConfig tu ket qua parse_args."""
    return ProcessingConfig(
        input_path=args.input,
        valid_path=args.valid,
        invalid_path=args.invalid,
        date_format=args.date_format,
        min_quantity=args.min_quantity,
        min_price=args.min_price,
        allow_duplicates=args.allow_duplicates,
        dry_run=args.dry_run,
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Diem khoi chay chinh cua CLI."""
    args = parse_args(argv)
    configure_logging(verbose=args.verbose)
    config = config_from_args(args)

    result = process_orders(config=config)
    return 0 if result.get("status") == "SUCCESS" else 1


if __name__ == "__main__":
    sys.exit(main())
